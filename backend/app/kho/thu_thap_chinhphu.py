"""
Thu thập danh mục văn bản pháp luật từ cổng vanban.chinhphu.vn.

VÌ SAO LÀ NGUỒN NÀY
-------------------
Đã khảo sát bốn nguồn (xem README, mục "Kho văn bản pháp luật"):

  vbpl.vn              — cơ sở dữ liệu quốc gia của Bộ Tư pháp, là nguồn DUY
                         NHẤT công bố trạng thái hiệu lực. Chặn truy cập tự
                         động (HTTP 403). Ta TÔN TRỌNG việc chặn này và không
                         tìm cách lách. Muốn dùng thì phải xin phép Bộ Tư pháp.
  vanban.chinhphu.vn   — mở, robots.txt ghi "Allow: /". Đang dùng.
  congbao.chinhphu.vn  — mở, là Công báo, dùng để đối chiếu.
  quangninh.gov.vn     — mở nhưng chưa tìm được trang danh mục văn bản.

GIỚI HẠN PHẢI BIẾT TRƯỚC KHI DÙNG
---------------------------------
Cổng này KHÔNG công bố trạng thái "còn hay hết hiệu lực". Nó cho:
số ký hiệu, ngày ban hành, ngày có hiệu lực, trích yếu, cơ quan, bản PDF.

Nghĩa là kho thu được trả lời tốt câu "văn bản này có thật không, số ký hiệu
và ngày có khớp không", nhưng KHÔNG trả lời được "văn bản này còn hiệu lực
không". Mọi bản ghi vì thế mang trạng thái "chưa xác định".

CÁCH CƯ XỬ VỚI MÁY CHỦ NHÀ NƯỚC
-------------------------------
Đây là máy chủ công. Bộ thu thập này:
  - tự giới hạn 1 lượt gọi mỗi giây, không chạy song song;
  - khai báo danh tính thật trong User-Agent, kèm nơi dùng;
  - dừng hẳn khi gặp 429 hoặc 503 thay vì thử lại dồn dập;
  - ghi lại tiến độ để chạy tiếp, không phải tải lại từ đầu.

Chạy:
    python -m app.kho.thu_thap_chinhphu --so-trang 5
    python -m app.kho.thu_thap_chinhphu --so-trang 20 --chi-tiet
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .lich_su import (
    VanBanThamChieu,
    chuan_hoa_so_ky_hieu,
    doan_loai_van_ban,
    gop_ban_ghi,
    ngay_iso,
    ngay_tu_ten_tep,
)

GOC = "https://vanban.chinhphu.vn"
DUONG_DAN_DANH_SACH = "/he-thong-van-ban"

# Khai báo danh tính thật. Người quản trị máy chủ nhà nước có quyền biết ai
# đang gọi và liên hệ được nếu thấy phiền.
#
# Bắt buộc KHÔNG DẤU: tiêu đề HTTP chỉ nhận latin-1, bỏ dấu tiếng Việt vào đây
# là hỏng ngay ở lượt gọi đầu tiên.
NHAN_DIEN = (
    "TroLyVanBan-PhuongDongTrieu/0.3 "
    "(+cong cu kiem tra the thuc van ban noi bo; "
    "thu thap danh muc van ban phap luat cong khai; 1 luot/giay)"
)

GIAN_CACH_GIAY = 1.0
CHO_TOI_DA_GIAY = 30

# Các nhóm loại văn bản trên cổng. typegroupid lấy từ chính đường dẫn của trang.
NHOM_LOAI = {
    1: "Hiến pháp / Luật",
    2: "Pháp lệnh / Nghị quyết",
    3: "Luật, Nghị quyết Quốc hội",
    4: "Nghị định, Nghị quyết Chính phủ",
    5: "Quyết định Thủ tướng",
    6: "Thông tư",
}


class LoiThuThap(Exception):
    pass


class LoiMayChuBan(LoiThuThap):
    """Máy chủ báo quá tải. Phải dừng, không được thử lại ngay."""


@dataclass
class KetQuaTrang:
    ban_ghi: list[VanBanThamChieu]
    truong_an: dict[str, str]      # __VIEWSTATE... để sang trang sau
    con_trang_sau: bool


class PhienThuThap:
    """Giữ cookie và các trường ẩn của ASP.NET giữa các lượt gọi."""

    def __init__(self, gian_cach: float = GIAN_CACH_GIAY):
        self._bo_cookie = urllib.request.HTTPCookieProcessor()
        self._mo = urllib.request.build_opener(self._bo_cookie)
        self._gian_cach = gian_cach
        self._lan_goi_cuoi = 0.0
        self.so_luot_goi = 0

    def _cho_den_luot(self) -> None:
        con_lai = self._gian_cach - (time.monotonic() - self._lan_goi_cuoi)
        if con_lai > 0:
            time.sleep(con_lai)
        self._lan_goi_cuoi = time.monotonic()

    def goi(self, duong_dan: str, du_lieu: dict | None = None) -> str:
        """Gọi một lượt, trả về HTML. `du_lieu` khác None thì gửi POST."""
        self._cho_den_luot()
        url = duong_dan if duong_dan.startswith("http") else GOC + duong_dan

        than = None
        if du_lieu is not None:
            than = urllib.parse.urlencode(du_lieu, encoding="utf-8").encode()

        yeu_cau = urllib.request.Request(url, data=than)
        yeu_cau.add_header("User-Agent", NHAN_DIEN)
        yeu_cau.add_header("Accept-Language", "vi,en;q=0.5")
        yeu_cau.add_header("Accept-Encoding", "gzip")
        if than is not None:
            yeu_cau.add_header("Content-Type", "application/x-www-form-urlencoded")

        try:
            with self._mo.open(yeu_cau, timeout=CHO_TOI_DA_GIAY) as tra_loi:
                tho = tra_loi.read()
                if tra_loi.headers.get("Content-Encoding") == "gzip":
                    tho = gzip.decompress(tho)
        except urllib.error.HTTPError as loi:
            if loi.code in (429, 503):
                raise LoiMayChuBan(
                    f"Máy chủ báo {loi.code} — đang quá tải hoặc đã chặn. "
                    "Dừng lại, thử lại sau vài giờ."
                ) from loi
            raise LoiThuThap(f"HTTP {loi.code} khi gọi {url}") from loi
        except urllib.error.URLError as loi:
            raise LoiThuThap(f"Không nối được tới {url}: {loi.reason}") from loi
        except (TimeoutError, OSError) as loi:
            # Máy chủ nhà nước chậm là chuyện thường, nhất là ở các trang sau
            # khi __VIEWSTATE đã phình to. Quá hạn KHÔNG được thoát ra thành
            # traceback: kho đã ghi sau mỗi trang nên phải dừng gọn và báo rõ
            # đã lấy tới đâu, để lần chạy sau nối tiếp được.
            raise LoiThuThap(f"Quá hạn chờ khi gọi {url}: {loi}") from loi

        self.so_luot_goi += 1
        return tho.decode("utf-8", errors="replace")


# ----------------------------------------------------------------------------
# Bóc dữ liệu khỏi HTML
#
# Cổng dùng ASP.NET GridView, mỗi dòng là một <tr> có ba dấu hiệu ổn định:
#     <span class="code">08/2026/QH16</span>
#     <span class="issued-date">24/04/2026</span>
#     <span class="substract">trích yếu…</span>
# và một liên kết chi tiết dạng /?pageid=…&docid=…
# ----------------------------------------------------------------------------

MAU_DONG = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
MAU_SO = re.compile(r'<span class="code">\s*(.*?)\s*</span>', re.S | re.I)
MAU_NGAY = re.compile(r'<span class="issued-date[^"]*">\s*(.*?)\s*</span>', re.S | re.I)
MAU_TRICH_YEU = re.compile(r'<span class="substract">\s*(.*?)\s*</span>', re.S | re.I)
MAU_DOCID = re.compile(r"docid=(\d+)", re.I)
MAU_PDF = re.compile(r'href="(https://datafiles\.chinhphu\.vn/[^"]+?\.(?:pdf|doc|docx))"', re.I)
MAU_THE = re.compile(r"<[^>]+>")
# Lấy MỌI input hidden, không chỉ nhóm __VIEWSTATE.
#
# Đây là chỗ đã mất công dò: nếu chỉ gửi lại các trường __ thì máy chủ vẫn
# trả HTTP 200 nhưng bảng rỗng — hỏng im lặng, không có thông báo lỗi nào.
# Trang này có 37 input hidden và GridView cần đủ cả 37 mới sang trang.
MAU_AN = re.compile(
    r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', re.I
)
MAU_AN_NGUOC = re.compile(
    r'<input[^>]*type="hidden"[^>]*value="([^"]*)"[^>]*name="([^"]+)"', re.I
)
MAU_POSTBACK = re.compile(r"__doPostBack\(&#39;([^&]+?)&#39;,&#39;Page\$(\w+)&#39;\)")


def _lam_sach(html: str) -> str:
    """Bỏ thẻ, giải mã thực thể, gộp khoảng trắng."""
    chu = MAU_THE.sub(" ", html)
    for tu, den in (
        ("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"),
        ("&quot;", '"'), ("&#39;", "'"),
    ):
        chu = chu.replace(tu, den)
    return re.sub(r"\s+", " ", chu).strip()


def _giai_ma_thuc_the(chuoi: str) -> str:
    """Giải mã thực thể HTML trong giá trị input — __VIEWSTATE hay chứa &amp;."""
    for tu, den in (("&amp;", "&"), ("&quot;", '"'), ("&#39;", "'"),
                    ("&lt;", "<"), ("&gt;", ">")):
        chuoi = chuoi.replace(tu, den)
    return chuoi


def boc_truong_an(html: str) -> dict[str, str]:
    """Lấy toàn bộ input hidden của form để gửi lại khi sang trang."""
    truong = {ten: _giai_ma_thuc_the(gt) for ten, gt in MAU_AN.findall(html)}
    for gt, ten in MAU_AN_NGUOC.findall(html):
        truong.setdefault(ten, _giai_ma_thuc_the(gt))
    return truong


def boc_mot_trang(html: str, nguon: str, hom_nay: str) -> KetQuaTrang:
    ban_ghi: list[VanBanThamChieu] = []

    for than_dong in MAU_DONG.findall(html):
        m_so = MAU_SO.search(than_dong)
        if not m_so:
            continue
        so_ky_hieu = _lam_sach(m_so.group(1))
        if not so_ky_hieu:
            continue

        m_ty = MAU_TRICH_YEU.search(than_dong)
        trich_yeu = _lam_sach(m_ty.group(1)) if m_ty else ""

        ngay = ""
        for m_ng in MAU_NGAY.finditer(than_dong):
            ngay = ngay_iso(_lam_sach(m_ng.group(1)))
            if ngay:
                break

        m_pdf = MAU_PDF.search(than_dong)
        link_pdf = m_pdf.group(1) if m_pdf else ""
        if not ngay and link_pdf:
            ngay = ngay_tu_ten_tep(link_pdf.rsplit("/", 1)[-1])

        m_id = MAU_DOCID.search(than_dong)
        docid = m_id.group(1) if m_id else ""

        ban_ghi.append(
            VanBanThamChieu(
                so_ky_hieu=so_ky_hieu,
                trich_yeu=trich_yeu,
                loai=doan_loai_van_ban(so_ky_hieu),
                ngay_ban_hanh=ngay,
                ma_tren_nguon=docid,
                link_chi_tiet=f"{GOC}/?pageid=27160&docid={docid}" if docid else "",
                link_tai_ve=link_pdf,
                nguon=nguon,
                ngay_thu_thap=hom_nay,
            )
        )

    return KetQuaTrang(
        ban_ghi=ban_ghi,
        truong_an=boc_truong_an(html),
        con_trang_sau=bool(MAU_POSTBACK.search(html)),
    )


MAU_HIEU_LUC = re.compile(
    r"Ngày có hiệu lực\s*</td>\s*<td[^>]*>\s*([^<]+)", re.I | re.S
)
MAU_CO_QUAN = re.compile(
    r"Cơ quan ban hành\s*</td>\s*<td[^>]*>\s*([^<]+)", re.I | re.S
)
MAU_LOAI = re.compile(
    r"Loại văn bản\s*</td>\s*<td[^>]*>\s*([^<]+)", re.I | re.S
)


def boc_trang_chi_tiet(html: str) -> dict[str, str]:
    """Lấy thêm ngày có hiệu lực, cơ quan, loại từ trang chi tiết."""
    ket_qua: dict[str, str] = {}
    if (m := MAU_HIEU_LUC.search(html)):
        ket_qua["ngay_co_hieu_luc"] = ngay_iso(_lam_sach(m.group(1)))
    if (m := MAU_CO_QUAN.search(html)):
        ket_qua["co_quan_ban_hanh"] = _lam_sach(m.group(1))
    if (m := MAU_LOAI.search(html)):
        ket_qua["loai"] = _lam_sach(m.group(1))
    return {k: v for k, v in ket_qua.items() if v}


# ----------------------------------------------------------------------------
# Kho trên đĩa: một dòng JSON cho một văn bản, khóa theo số ký hiệu chuẩn hóa
# ----------------------------------------------------------------------------

def duong_dan_kho(thu_muc: Path | None = None) -> Path:
    if thu_muc is not None:
        return thu_muc / "van-ban-phap-luat.jsonl"
    trong_docker = Path("/srv/data")
    goc = trong_docker if trong_docker.exists() else Path(__file__).resolve().parents[3] / "data"
    return goc / "kho" / "van-ban-phap-luat.jsonl"


def doc_kho(duong_dan: Path) -> dict[str, VanBanThamChieu]:
    if not duong_dan.exists():
        return {}
    kho: dict[str, VanBanThamChieu] = {}
    with io.open(duong_dan, encoding="utf-8") as tep:
        for dong in tep:
            dong = dong.strip()
            if not dong:
                continue
            try:
                vb = VanBanThamChieu(**json.loads(dong))
            except (json.JSONDecodeError, TypeError):
                continue          # dòng hỏng thì bỏ qua, không làm sập cả kho
            kho[vb.khoa] = vb
    return kho


def ghi_kho(duong_dan: Path, kho: dict[str, VanBanThamChieu]) -> None:
    """
    Ghi qua tệp tạm rồi mới đổi tên, để nếu chết giữa chừng thì kho cũ
    vẫn còn nguyên chứ không bị cụt.
    """
    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    tam = duong_dan.with_suffix(".jsonl.tam")
    with io.open(tam, "w", encoding="utf-8") as tep:
        for khoa in sorted(kho):
            tep.write(json.dumps(kho[khoa].thanh_dict(), ensure_ascii=False) + "\n")
    tam.replace(duong_dan)


# ----------------------------------------------------------------------------

def thu_thap(
    so_trang: int = 5,
    nhom_loai: int = 4,
    lay_chi_tiet: bool = False,
    thu_muc: Path | None = None,
) -> dict[str, int]:
    """
    Thu thập `so_trang` trang danh mục của một nhóm loại văn bản.

    Trả về thống kê để người chạy biết đã được gì, không phải đoán.
    """
    hom_nay = date.today().isoformat()
    duong_dan = duong_dan_kho(thu_muc)
    kho = doc_kho(duong_dan)
    so_ban_dau = len(kho)

    phien = PhienThuThap()
    dia_chi = (
        f"{DUONG_DAN_DANH_SACH}?classid=1&mode=1&typegroupid={nhom_loai}"
    )
    nguon = GOC + dia_chi

    print(f"Nguồn      : {nguon}")
    print(f"Kho hiện có: {so_ban_dau} văn bản → {duong_dan}")
    print(f"Nhịp gọi   : {GIAN_CACH_GIAY:g} giây/lượt (không chạy song song)")
    print()

    html = phien.goi(dia_chi)
    so_moi = so_cap_nhat = 0
    dau_van_tay_trang_truoc: frozenset[str] | None = None

    for chi_so_trang in range(1, so_trang + 1):
        trang = boc_mot_trang(html, nguon, hom_nay)
        if not trang.ban_ghi:
            print(f"  trang {chi_so_trang}: không bóc được dòng nào — dừng.")
            break

        # Chốt chặn chống hỏng im lặng.
        #
        # Nếu gửi thiếu trường ẩn, máy chủ vẫn trả HTTP 200 và một trang hợp lệ
        # — chỉ là vẫn nội dung cũ. Không có chốt này thì bộ thu thập sẽ chạy
        # hết số trang, báo "thành công", mà thực ra lấy đi lấy lại một trang.
        dau_van_tay = frozenset(vb.khoa for vb in trang.ban_ghi)
        if dau_van_tay == dau_van_tay_trang_truoc:
            print(
                f"  trang {chi_so_trang}: trùng hệt trang trước — phân trang "
                "không ăn, dừng để khỏi ghi dữ liệu giả."
            )
            break
        dau_van_tay_trang_truoc = dau_van_tay

        for vb in trang.ban_ghi:
            if lay_chi_tiet and vb.link_chi_tiet:
                try:
                    them = boc_trang_chi_tiet(phien.goi(vb.link_chi_tiet))
                    for ten, gia_tri in them.items():
                        setattr(vb, ten, gia_tri)
                except LoiMayChuBan:
                    raise
                except LoiThuThap as loi:
                    print(f"    (bỏ qua chi tiết {vb.so_ky_hieu}: {loi})")

            if vb.khoa in kho:
                kho[vb.khoa] = gop_ban_ghi(kho[vb.khoa], vb)
                so_cap_nhat += 1
            else:
                kho[vb.khoa] = vb
                so_moi += 1

        print(f"  trang {chi_so_trang}: {len(trang.ban_ghi)} văn bản")
        ghi_kho(duong_dan, kho)      # ghi sau mỗi trang để chạy tiếp được

        if chi_so_trang >= so_trang or not trang.con_trang_sau:
            break

        muc_tieu = MAU_POSTBACK.search(html)
        if not muc_tieu:
            break
        truong = dict(trang.truong_an)
        truong["__EVENTTARGET"] = muc_tieu.group(1)
        truong["__EVENTARGUMENT"] = f"Page${chi_so_trang + 1}"
        try:
            html = phien.goi(dia_chi, du_lieu=truong)
        except LoiMayChuBan:
            raise
        except LoiThuThap as loi:
            # Đứt giữa chừng thì giữ những gì đã lấy được, đừng vứt cả mẻ.
            print(f"  dừng ở trang {chi_so_trang}: {loi}")
            break

    thong_ke = {
        "moi": so_moi,
        "cap_nhat": so_cap_nhat,
        "tong_trong_kho": len(kho),
        "so_luot_goi": phien.so_luot_goi,
    }
    print()
    print(f"Thêm mới   : {so_moi}")
    print(f"Cập nhật   : {so_cap_nhat}")
    print(f"Tổng trong kho: {len(kho)}")
    print(f"Số lượt gọi máy chủ: {phien.so_luot_goi}")
    return thong_ke


def main(doi_so: list[str] | None = None) -> int:
    bo_doc = argparse.ArgumentParser(
        description="Thu thập danh mục văn bản pháp luật từ vanban.chinhphu.vn",
    )
    bo_doc.add_argument("--so-trang", type=int, default=5,
                        help="số trang danh mục cần lấy (mỗi trang ~50 văn bản)")
    bo_doc.add_argument("--nhom-loai", type=int, default=4,
                        help="; ".join(f"{k}={v}" for k, v in NHOM_LOAI.items()))
    bo_doc.add_argument("--chi-tiet", action="store_true",
                        help="lấy thêm ngày có hiệu lực (tốn thêm 1 lượt gọi mỗi văn bản)")
    bo_doc.add_argument("--thu-muc", type=Path, default=None)
    tham_so = bo_doc.parse_args(doi_so)

    try:
        thu_thap(
            so_trang=tham_so.so_trang,
            nhom_loai=tham_so.nhom_loai,
            lay_chi_tiet=tham_so.chi_tiet,
            thu_muc=tham_so.thu_muc,
        )
    except LoiMayChuBan as loi:
        print(f"\nDỪNG: {loi}", file=sys.stderr)
        return 2
    except LoiThuThap as loi:
        print(f"\nLỗi thu thập: {loi}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
