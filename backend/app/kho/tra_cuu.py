"""
Bóc trích dẫn pháp lý khỏi dòng căn cứ và tra vào kho.

VÌ SAO KHÔNG CẦN MÔ HÌNH NGÔN NGỮ Ở ĐÂY
---------------------------------------
Nghe thì việc "đọc hiểu một dòng căn cứ" có vẻ cần hiểu ngôn ngữ. Thực ra
không: chính Nghị định 30 đã chuẩn hóa cách viết số ký hiệu thành
`số/năm/tên loại-cơ quan`, và dòng căn cứ trong văn bản hành chính Việt Nam
theo một khuôn rất chặt:

    Căn cứ <Tên loại> số <số ký hiệu> ngày <d> tháng <m> năm <y> của <cơ quan> <trích yếu>;

Nên một mẫu nhận dạng là đủ. Chỗ khó không nằm ở việc đọc, mà ở việc **có dữ
liệu đúng để đối chiếu** — và dữ liệu thì mô hình không sinh ra được.

RANH GIỚI QUAN TRỌNG NHẤT CỦA FILE NÀY
--------------------------------------
    "Không tìm thấy trong kho"  KHÁC  "Văn bản không tồn tại"

Kho hiện chỉ có vài trăm văn bản, phủ một khoảng thời gian hẹp. Một tờ trình
viện dẫn Nghị định 30/2020 là hoàn toàn đúng, nhưng nghị định đó nằm ngoài
khoảng kho đang có. Nếu báo "không tìm thấy văn bản này" thì đó là báo sai
trên một căn cứ hoàn toàn hợp lệ — loại báo sai tệ nhất, vì nó khiến người
dùng mất tin vào cả hệ thống.

Vì vậy `tra_cuu` chỉ kết luận khi có bằng chứng dương tính, và luôn kèm
`ly_do_khong_ket_luan` để bộ kiểm tra biết vì sao mình im lặng.
"""

from __future__ import annotations

import functools
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .lich_su import (
    CHUA_XAC_DINH,
    HET_HIEU_LUC,
    VanBanThamChieu,
    chuan_hoa_so_ky_hieu,
    gop_dong_tu,
    ngay_iso,
)

# ---------------------------------------------------------------------------
# Bóc trích dẫn
# ---------------------------------------------------------------------------

# Số ký hiệu văn bản quy phạm pháp luật: số/năm/loại-cơ quan
# Chấp nhận cả chữ Đ và D vì người soạn hay gõ lẫn.
MAU_SO_KY_HIEU = re.compile(
    r"(?P<so>\d{1,5})\s*/\s*(?P<nam>(?:19|20)\d{2})\s*/\s*"
    r"(?P<ky_hieu>[A-Za-zĐđÐ][A-Za-zĐđÐ\-\.]{1,20})"
)

# Số ký hiệu văn bản hành chính: số/loại-cơ quan (không có năm)
MAU_SO_HANH_CHINH = re.compile(
    r"(?P<so>\d{1,5})\s*/\s*(?P<ky_hieu>[A-Za-zĐđÐ][A-Za-zĐđÐ\-\.]{1,20})"
)

MAU_NGAY_DAY_DU = re.compile(
    r"ng[àa]y\s+(?P<ngay>\d{1,2})\s+th[áa]ng\s+(?P<thang>\d{1,2})\s+"
    r"n[ăa]m\s+(?P<nam>\d{4})",
    re.IGNORECASE,
)
MAU_NGAY_RUT_GON = re.compile(
    r"ng[àa]y\s+(?P<ngay>\d{1,2})\s*/\s*(?P<thang>\d{1,2})\s*/\s*(?P<nam>\d{4})",
    re.IGNORECASE,
)

# Tên loại đứng ngay sau "Căn cứ"
MAU_TEN_LOAI = re.compile(
    r"C[ăa]n\s+c[ứu]\s+(?P<loai>"
    r"Hi[ếe]n\s+ph[áa]p|Lu[ậa]t|B[ộo]\s+lu[ậa]t|Ph[áa]p\s+l[ệe]nh|"
    r"Ngh[ịi]\s+quy[ếe]t|Ngh[ịi]\s+đ[ịi]nh|Quy[ếe]t\s+đ[ịi]nh|"
    r"Th[ôo]ng\s+t[ưu](?:\s+li[êe]n\s+t[ịi]ch)?|Ch[ỉi]\s+th[ịi]|"
    r"K[ếe]\s+ho[ạa]ch|C[ôo]ng\s+v[ăa]n|Th[ôo]ng\s+b[áa]o"
    r")",
    re.IGNORECASE,
)

# Bảng đối chiếu tên loại viết ra chữ với phần chữ trong số ký hiệu.
# Dùng để bắt lỗi "Nghị định số 01/2011/TT-BNV" — loại nói một đằng, ký hiệu
# một nẻo, thường do sao chép rồi sửa nửa vời.
KY_HIEU_THEO_LOAI = {
    "nghị định": {"ND-CP"},
    "thông tư": {"TT-", "TTLT-"},
    "quyết định": {"QD-"},
    "nghị quyết": {"NQ-"},
    "chỉ thị": {"CT-"},
    "pháp lệnh": {"PL-", "UBTVQH"},
    "luật": {"QH"},
    "bộ luật": {"QH"},
    "hiến pháp": {"QH"},
}


@dataclass
class TrichDan:
    """Một trích dẫn pháp lý bóc được từ dòng căn cứ."""

    nguyen_van: str
    so_ky_hieu: str = ""
    ten_loai: str = ""
    ngay_trong_van_ban: str = ""     # ISO, ngày mà văn bản người dùng ghi
    la_quy_pham: bool = False        # có dạng số/năm/loại hay không

    @property
    def khoa(self) -> str:
        return chuan_hoa_so_ky_hieu(self.so_ky_hieu)

    @property
    def du_de_tra_cuu(self) -> bool:
        return bool(self.so_ky_hieu)


def boc_trich_dan(dong: str) -> TrichDan:
    """
    Bóc một dòng căn cứ thành trích dẫn có cấu trúc.

    Không bóc được thì trả về TrichDan rỗng chứ không đoán — dòng căn cứ có
    thể là "Căn cứ ý kiến của Phòng Tài chính…" vốn không có số ký hiệu nào.
    """
    sach = gop_dong_tu(" ".join(dong.split()))
    td = TrichDan(nguyen_van=dong.strip())

    if (m := MAU_TEN_LOAI.search(sach)):
        td.ten_loai = " ".join(m.group("loai").split()).lower()

    if (m := MAU_SO_KY_HIEU.search(sach)):
        td.so_ky_hieu = f"{m.group('so')}/{m.group('nam')}/{m.group('ky_hieu')}"
        td.la_quy_pham = True
    elif (m := MAU_SO_HANH_CHINH.search(sach)):
        # Chỉ nhận khi có chữ "số" đứng trước, tránh bắt nhầm ngày 14/6/2025
        truoc = sach[: m.start()].lower()
        if re.search(r"s[ốô]\s*:?\s*$", truoc.strip() + " ") or re.search(
            r"s[ốô]\s*:?\s*$", truoc
        ):
            td.so_ky_hieu = f"{m.group('so')}/{m.group('ky_hieu')}"

    for mau in (MAU_NGAY_DAY_DU, MAU_NGAY_RUT_GON):
        if (m := mau.search(sach)):
            try:
                td.ngay_trong_van_ban = date(
                    int(m.group("nam")), int(m.group("thang")), int(m.group("ngay"))
                ).isoformat()
            except ValueError:
                pass
            break

    return td


def loai_khop_ky_hieu(ten_loai: str, so_ky_hieu: str) -> bool | None:
    """
    Tên loại viết ra chữ có khớp phần chữ trong số ký hiệu không.

    Trả None khi không đủ dữ kiện để kết luận — im lặng còn hơn báo bừa.
    """
    if not ten_loai or not so_ky_hieu:
        return None
    dau_hieu = KY_HIEU_THEO_LOAI.get(ten_loai)
    if not dau_hieu:
        return None
    khoa = chuan_hoa_so_ky_hieu(so_ky_hieu)
    return any(d in khoa for d in dau_hieu)


# ---------------------------------------------------------------------------
# Kho tra cứu
# ---------------------------------------------------------------------------


@dataclass
class KetQuaTra:
    """Kết quả tra một trích dẫn vào kho."""

    tim_thay: bool = False
    ban_ghi: VanBanThamChieu | None = None

    # Vì sao không kết luận được. Có giá trị nghĩa là hệ thống CỐ Ý im lặng,
    # và bộ kiểm tra dùng nó để giải thích cho người dùng.
    ly_do_khong_ket_luan: str = ""

    # Nằm trong khoảng thời gian kho có phủ hay không. Chỉ khi phủ mà vẫn
    # không tìm thấy thì mới đáng nghi.
    trong_pham_vi_kho: bool = False


def duoi_ky_hieu(so_ky_hieu: str) -> str:
    """
    Phần chữ cuối của số ký hiệu, ví dụ "30/2020/NĐ-CP" -> "ND-CP".

    Dùng để biết kho đang phủ những LOẠI văn bản nào.
    """
    khoa = chuan_hoa_so_ky_hieu(so_ky_hieu)
    return khoa.rsplit("/", 1)[-1] if "/" in khoa else khoa


@dataclass
class KhoTraCuu:
    theo_khoa: dict[str, VanBanThamChieu] = field(default_factory=dict)
    ngay_som_nhat: str = ""
    ngay_muon_nhat: str = ""
    nguon: str = ""

    # Các loại văn bản kho thực sự có, suy ra từ chính dữ liệu chứ không khai
    # báo tay — khai tay thì sửa kho xong quên sửa khai báo là lệch ngay.
    cac_loai_co_trong_kho: set[str] = field(default_factory=set)

    @property
    def so_ban_ghi(self) -> int:
        return len(self.theo_khoa)

    @property
    def co_du_lieu(self) -> bool:
        return bool(self.theo_khoa)

    def tra(self, td: TrichDan) -> KetQuaTra:
        if not self.co_du_lieu:
            return KetQuaTra(
                ly_do_khong_ket_luan="kho văn bản pháp luật chưa có dữ liệu"
            )
        if not td.du_de_tra_cuu:
            return KetQuaTra(
                ly_do_khong_ket_luan="dòng căn cứ không có số ký hiệu để tra"
            )

        ban_ghi = self.theo_khoa.get(td.khoa)
        if ban_ghi is not None:
            return KetQuaTra(tim_thay=True, ban_ghi=ban_ghi, trong_pham_vi_kho=True)

        # "Đáng nghi vì không tra ra" chỉ đúng khi kho lẽ ra PHẢI có văn bản
        # này — nghĩa là phải thỏa CẢ HAI điều kiện.
        #
        # Bỏ điều kiện thứ hai là sinh ra một lớp báo nhầm: kho hiện chỉ có
        # nghị định và thông tư của trung ương, không có lấy một quyết định
        # nào của UBND tỉnh. Một tờ trình viện dẫn quyết định của tỉnh ban
        # hành năm nay sẽ rơi đúng vào khoảng thời gian kho phủ, và bị báo
        # "chưa đối soát được" — trong khi kho chưa bao giờ chứa loại đó.
        dung_khoang_thoi_gian = bool(
            td.ngay_trong_van_ban
            and self.ngay_som_nhat
            and self.ngay_som_nhat <= td.ngay_trong_van_ban <= self.ngay_muon_nhat
        )
        co_loai_nay = duoi_ky_hieu(td.so_ky_hieu) in self.cac_loai_co_trong_kho

        if not dung_khoang_thoi_gian:
            ly_do = "văn bản nằm ngoài khoảng thời gian kho đang có"
        elif not co_loai_nay:
            ly_do = "kho chưa thu thập loại văn bản này"
        else:
            ly_do = ""

        return KetQuaTra(
            trong_pham_vi_kho=dung_khoang_thoi_gian and co_loai_nay,
            ly_do_khong_ket_luan=ly_do,
        )


def duong_dan_kho_mac_dinh() -> Path:
    trong_docker = Path("/srv/data")
    goc = trong_docker if trong_docker.exists() else (
        Path(__file__).resolve().parents[3] / "data"
    )
    return goc / "kho" / "van-ban-phap-luat.jsonl"


@functools.lru_cache(maxsize=2)
def nap_kho(duong_dan: str | None = None) -> KhoTraCuu:
    """
    Nạp kho vào bộ nhớ. Kho vài nghìn bản ghi thì giữ hết trong bộ nhớ là
    nhanh nhất và đơn giản nhất; chưa cần tới cơ sở dữ liệu.
    """
    p = Path(duong_dan) if duong_dan else duong_dan_kho_mac_dinh()
    kho = KhoTraCuu()
    if not p.exists():
        return kho

    ngay: list[str] = []
    with io.open(p, encoding="utf-8") as tep:
        for dong in tep:
            dong = dong.strip()
            if not dong:
                continue
            try:
                vb = VanBanThamChieu(**json.loads(dong))
            except (json.JSONDecodeError, TypeError):
                continue
            kho.theo_khoa[vb.khoa] = vb
            kho.cac_loai_co_trong_kho.add(duoi_ky_hieu(vb.so_ky_hieu))
            if vb.ngay_ban_hanh:
                ngay.append(vb.ngay_ban_hanh)
            if vb.nguon and not kho.nguon:
                kho.nguon = vb.nguon

    if ngay:
        kho.ngay_som_nhat = min(ngay)
        kho.ngay_muon_nhat = max(ngay)
    return kho


def xoa_bo_nho_dem_kho() -> None:
    nap_kho.cache_clear()
