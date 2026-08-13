"""
Sinh ra bản .docx đã chuẩn hóa thể thức, kèm dấu vết theo dõi thay đổi
để người dùng mở bằng Word là thấy rõ từng chỗ đã sửa và tự bấm
Chấp nhận hoặc Từ chối từng cái.

Nguyên tắc phân loại — quan trọng hơn cả phần kỹ thuật:

  SỬA TỰ ĐỘNG  chỉ những gì có đáp án duy nhất và không đụng tới ý nghĩa:
               phông chữ, cỡ chữ, đậm nghiêng, lề trang, giãn dòng,
               thụt đầu dòng, số 0 đứng trước ngày tháng, cụm từ cố định.

  KHÔNG TỰ SỬA những gì cần người quyết định: số ký hiệu văn bản, thứ tự
               căn cứ, tên đơn vị sai, cơ quan đã giải thể. Máy sửa hộ mấy
               thứ này là làm hỏng văn bản mà người dùng không biết.

Danh sách việc máy không tự sửa được luôn được trả về cùng file, để người
dùng biết còn phải làm gì bằng tay.
"""

from __future__ import annotations

import copy
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from lxml import etree

from ..kho.lich_su import DONG_TU, tim_dong_tu
from ..rules.loader import BoQuyTac
from .components import (
    CAN_CU,
    KHONG_XAC_DINH,
    NOI_DUNG,
    SO_KY_HIEU,
    ThanhPhanNhanDien,
)
from .docx_reader import TaiLieu
from .ooxml_utils import (
    NS,
    BoDemThayDoi,
    ban_sao_sach,
    cac_run_trong_doan,
    dat_cong_tac,
    dat_the_ppr,
    dat_the_rpr,
    ghi_dau_vet_ppr,
    ghi_dau_vet_rpr,
    lay_hoac_tao_ppr,
    lay_hoac_tao_rpr,
    q,
)

TAC_GIA = "Trợ lý kiểm tra văn bản"

MM_MOT_INCH = 25.4
TWIP_MOT_INCH = 1440


def mm_sang_twip(mm: float) -> int:
    return round(mm / MM_MOT_INCH * TWIP_MOT_INCH)


def cm_sang_twip(cm: float) -> int:
    return round(cm / 2.54 * TWIP_MOT_INCH)


def giu_kieu_hoa(chu_cu: str, chu_moi: str) -> str:
    """
    Giữ nguyên kiểu viết hoa của chỗ cũ khi thay bằng chữ mới.

    Cần thiết vì việc dò cụm từ chạy không phân biệt hoa thường, còn chuỗi
    thay thế trong file cấu hình thì viết thường. Không xử lý thì câu
    "Kính đề nghị quý cấp…" đứng đầu câu bị hạ thành "kính đề nghị…" —
    máy vừa sửa một lỗi vừa tạo ra một lỗi mới.
    """
    if not chu_cu or not chu_moi:
        return chu_moi
    if chu_cu.isupper() and len(chu_cu) > 1:
        return chu_moi.upper()
    if chu_cu[0].isupper():
        return chu_moi[0].upper() + chu_moi[1:]
    return chu_moi


@dataclass
class KetQuaSua:
    duong_dan_ra: Path | None = None
    da_sua: list[str] = field(default_factory=list)
    phai_sua_tay: list[str] = field(default_factory=list)
    so_thay_doi: int = 0


class BoSuaDocx:
    def __init__(
        self,
        duong_dan_vao: Path,
        tai_lieu: TaiLieu,
        thanh_phan: dict[int, ThanhPhanNhanDien],
        quy_tac: BoQuyTac,
        cau_hinh_chinh_ta: dict | None = None,
    ):
        self.duong_dan_vao = Path(duong_dan_vao)
        self.tai_lieu = tai_lieu
        self.thanh_phan = thanh_phan
        self.qt = quy_tac
        self.cf_chinh_ta = cau_hinh_chinh_ta or {}

        self.bo_dem = BoDemThayDoi()
        self.thoi_diem = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.kq = KetQuaSua()
        self._da_ghi_nhan: set[str] = set()

    # ------------------------------------------------------------------
    def sua(self, duong_dan_ra: Path, theo_doi_thay_doi: bool = True) -> KetQuaSua:
        self.theo_doi = theo_doi_thay_doi
        duong_dan_ra = Path(duong_dan_ra)

        with zipfile.ZipFile(self.duong_dan_vao) as z:
            xml_goc = z.read("word/document.xml")
            cac_muc = z.infolist()
            noi_dung_khac = {
                m.filename: z.read(m.filename)
                for m in cac_muc
                if m.filename != "word/document.xml"
            }

        root = etree.fromstring(xml_goc)
        body = root.find("w:body", NS)
        if body is None:
            raise ValueError("File Word không có phần thân văn bản.")

        self._sua_trang_giay(body)
        self._sua_cac_doan(body)
        self._ghi_nhan_viec_phai_sua_tay()

        duong_dan_ra.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(
            duong_dan_ra, "w", zipfile.ZIP_DEFLATED
        ) as z_ra:
            for m in cac_muc:
                if m.filename == "word/document.xml":
                    z_ra.writestr(
                        m.filename,
                        etree.tostring(
                            root,
                            xml_declaration=True,
                            encoding="UTF-8",
                            standalone=True,
                        ),
                    )
                else:
                    z_ra.writestr(m, noi_dung_khac[m.filename])

        self.kq.duong_dan_ra = duong_dan_ra
        return self.kq

    # ------------------------------------------------------------------
    def _ghi(self, mo_ta: str) -> None:
        if mo_ta not in self._da_ghi_nhan:
            self._da_ghi_nhan.add(mo_ta)
            self.kq.da_sua.append(mo_ta)
        self.kq.so_thay_doi += 1

    # ------------------------------------------------------------------
    # 1. Khổ giấy và lề — sửa thẳng, không gắn dấu vết
    #    (thay đổi ở mức toàn tài liệu, Word hiển thị dấu vết loại này rất khó hiểu)
    # ------------------------------------------------------------------
    def _sua_trang_giay(self, body) -> None:
        cf = self.qt.trang_giay
        cf_le = cf.get("le", {})

        for sect in body.iter(q("sectPr")):
            trang = self.tai_lieu.trang

            # Khổ giấy
            pg_sz = sect.find(q("pgSz"))
            if pg_sz is not None and trang.huong != "ngang":
                rong = float(pg_sz.get(q("w")) or 0)
                cao = float(pg_sz.get(q("h")) or 0)
                chuan_rong = mm_sang_twip(cf.get("rong_mm", 210))
                chuan_cao = mm_sang_twip(cf.get("cao_mm", 297))
                dung_sai = mm_sang_twip(cf.get("dung_sai_kho_giay_mm", 2))
                if (
                    abs(rong - chuan_rong) > dung_sai
                    or abs(cao - chuan_cao) > dung_sai
                ):
                    pg_sz.set(q("w"), str(chuan_rong))
                    pg_sz.set(q("h"), str(chuan_cao))
                    self._ghi("Đặt lại khổ giấy A4")

            # Lề trang — chỉ chỉnh khi đang nằm ngoài khoảng, và chỉnh về
            # mép gần nhất của khoảng cho phép để thay đổi là nhỏ nhất
            pg_mar = sect.find(q("pgMar"))
            if pg_mar is None:
                continue

            cac_le = [
                ("top", "tren_mm", "trên"),
                ("bottom", "duoi_mm", "dưới"),
                ("left", "trai_mm", "trái"),
                ("right", "phai_mm", "phải"),
            ]
            for thuoc_tinh, khoa, ten_viet in cac_le:
                khoang = cf_le.get(khoa)
                gia_tri = pg_mar.get(q(thuoc_tinh))
                if not khoang or gia_tri is None:
                    continue

                # Làm tròn tới 0,1 mm giống bộ đọc trước khi so.
                # Không làm tròn thì 20 mm quy đổi qua twip rồi quy đổi ngược
                # thành 20,0025 mm và bị coi là vượt khoảng — hệ quả là file
                # đúng thể thức vẫn bị ghi một thay đổi rỗng.
                hien_tai_mm = round(
                    float(gia_tri) / TWIP_MOT_INCH * MM_MOT_INCH, 1
                )
                if khoang[0] <= hien_tai_mm <= khoang[1]:
                    continue

                moi_mm = khoang[0] if hien_tai_mm < khoang[0] else khoang[1]
                pg_mar.set(q(thuoc_tinh), str(mm_sang_twip(moi_mm)))
                self._ghi(
                    f"Đặt lại lề {ten_viet} về {moi_mm:g} mm "
                    f"(trước đó {hien_tai_mm:.0f} mm)"
                )

    # ------------------------------------------------------------------
    # 2. Từng đoạn văn
    # ------------------------------------------------------------------
    def _sua_cac_doan(self, body) -> None:
        cf_phong = self.qt.phong_chu
        ten_phong_chuan = cf_phong.get("ten_chuan", "Times New Roman")
        phong_tuong_duong = {
            t.lower() for t in cf_phong.get("ten_tuong_duong", [ten_phong_chuan])
        }

        # Thứ tự duyệt phải TRÙNG với bộ đọc, nếu không thì chỉ số đoạn lệch
        # và quy tắc sẽ áp nhầm thành phần.
        for chi_so, p in enumerate(body.iter(q("p"))):
            if chi_so >= len(self.tai_lieu.cac_doan):
                break

            doan_da_doc = self.tai_lieu.cac_doan[chi_so]
            nhan_dien = self.thanh_phan.get(chi_so)
            ma_thanh_phan = nhan_dien.ma_thanh_phan if nhan_dien else None
            do_tin_cay = nhan_dien.do_tin_cay if nhan_dien else 0.0

            self._sua_phong_chu(p, doan_da_doc, ten_phong_chuan, phong_tuong_duong)

            if (
                ma_thanh_phan
                and ma_thanh_phan not in (KHONG_XAC_DINH, CAN_CU)
                and do_tin_cay >= 0.9
            ):
                self._sua_theo_thanh_phan(p, doan_da_doc, ma_thanh_phan)

            if ma_thanh_phan in (NOI_DUNG, CAN_CU) and not doan_da_doc.trong_bang:
                self._sua_dinh_dang_doan(p, doan_da_doc)

            self._sua_van_ban_trong_doan(p, ma_thanh_phan)

    # ------------------------------------------------------------------
    def _sua_phong_chu(
        self,
        p,
        doan_da_doc,
        ten_chuan: str,
        tuong_duong: set[str],
    ) -> None:
        for r in cac_run_trong_doan(p):
            if not r.findall(q("t")):
                continue

            rpr = lay_hoac_tao_rpr(r)
            fonts = rpr.find(q("rFonts"))
            phong_hien_tai = None
            if fonts is not None:
                phong_hien_tai = fonts.get(q("ascii")) or fonts.get(q("hAnsi"))

            # Phông kế thừa từ kiểu dáng cũng phải sửa, nên lấy giá trị
            # đã giải kế thừa từ bộ đọc khi run không tự khai báo
            if phong_hien_tai is None:
                phong_hien_tai = doan_da_doc.chu.phong

            if phong_hien_tai and phong_hien_tai.lower() in tuong_duong:
                continue

            rpr_cu = ban_sao_sach(rpr)
            fonts = dat_the_rpr(rpr, "rFonts")
            for thuoc_tinh in ("ascii", "hAnsi", "cs", "eastAsia"):
                fonts.set(q(thuoc_tinh), ten_chuan)

            self._gan_dau_vet_rpr(rpr, rpr_cu)
            self._ghi(
                f"Đổi phông chữ về {ten_chuan}"
                + (f" (trước đó {phong_hien_tai})" if phong_hien_tai else "")
            )

    # ------------------------------------------------------------------
    def _sua_theo_thanh_phan(self, p, doan_da_doc, ma_thanh_phan: str) -> None:
        quy_tac = self.qt.quy_tac_thanh_phan(ma_thanh_phan)
        if not quy_tac:
            return

        ten_hien_thi = quy_tac.get("ten_hien_thi", ma_thanh_phan)
        khoang_co = quy_tac.get("co_chu")
        yeu_cau_dam = quy_tac.get("in_dam")
        yeu_cau_nghieng = quy_tac.get("in_nghieng")

        co_hien_tai = doan_da_doc.chu.co_chu_pt
        can_sua_co = (
            khoang_co
            and co_hien_tai is not None
            and not (khoang_co[0] <= co_hien_tai <= khoang_co[1])
        )
        can_sua_dam = (
            yeu_cau_dam is not None and doan_da_doc.chu.in_dam != yeu_cau_dam
        )
        can_sua_nghieng = (
            yeu_cau_nghieng is not None
            and doan_da_doc.chu.in_nghieng != yeu_cau_nghieng
        )

        if not (can_sua_co or can_sua_dam or can_sua_nghieng):
            return

        # Cỡ chữ mới: kéo về mép gần nhất của khoảng cho phép
        co_moi = None
        if can_sua_co:
            co_moi = (
                khoang_co[0] if co_hien_tai < khoang_co[0] else khoang_co[1]
            )

        for r in cac_run_trong_doan(p):
            if not r.findall(q("t")):
                continue

            rpr = lay_hoac_tao_rpr(r)
            rpr_cu = ban_sao_sach(rpr)

            if co_moi is not None:
                nua_diem = str(int(round(co_moi * 2)))
                dat_the_rpr(rpr, "sz").set(q("val"), nua_diem)
                dat_the_rpr(rpr, "szCs").set(q("val"), nua_diem)

            if can_sua_dam:
                dat_cong_tac(rpr, "b", yeu_cau_dam)
                dat_cong_tac(rpr, "bCs", yeu_cau_dam)

            if can_sua_nghieng:
                dat_cong_tac(rpr, "i", yeu_cau_nghieng)
                dat_cong_tac(rpr, "iCs", yeu_cau_nghieng)

            self._gan_dau_vet_rpr(rpr, rpr_cu)

        if can_sua_co:
            self._ghi(
                f"Đặt {ten_hien_thi.lower()} về cỡ chữ {co_moi:g} "
                f"(trước đó {co_hien_tai:g})"
            )
        if can_sua_dam:
            self._ghi(
                f"{'Bật' if yeu_cau_dam else 'Tắt'} in đậm cho "
                f"{ten_hien_thi.lower()}"
            )
        if can_sua_nghieng:
            self._ghi(
                f"{'Bật' if yeu_cau_nghieng else 'Tắt'} in nghiêng cho "
                f"{ten_hien_thi.lower()}"
            )

    # ------------------------------------------------------------------
    def _sua_dinh_dang_doan(self, p, doan_da_doc) -> None:
        cf = self.qt.doan_van_noi_dung
        gian = cf.get("gian_dong", {})
        cach = cf.get("cach_doan_pt", {})
        thut_cho_phep = cf.get("thut_dau_dong_cm", [])
        dung_sai = cf.get("dung_sai_cm", 0.05)

        can_sua: list[str] = []
        ppr = lay_hoac_tao_ppr(p)
        ppr_cu = ban_sao_sach(ppr)

        # --- Giãn dòng ---
        toi_thieu = gian.get("toi_thieu", 1.0)
        toi_da = gian.get("toi_da", 1.5)
        gd = doan_da_doc.gian_dong
        if gd is not None and not (toi_thieu - 0.01 <= gd <= toi_da + 0.01):
            moi = toi_thieu if gd < toi_thieu else toi_da
            spacing = dat_the_ppr(ppr, "spacing")
            spacing.set(q("line"), str(int(round(moi * 240))))
            spacing.set(q("lineRule"), "auto")
            can_sua.append(
                f"Đặt giãn dòng về {moi:g} (trước đó {gd:.2f})"
            )

        # --- Khoảng cách sau đoạn ---
        toi_thieu_cach = cach.get("toi_thieu", 6)
        tong_cach = doan_da_doc.cach_truoc_pt + doan_da_doc.cach_sau_pt
        if tong_cach < toi_thieu_cach and not doan_da_doc.la_dong_trong:
            spacing = dat_the_ppr(ppr, "spacing")
            spacing.set(q("after"), str(int(toi_thieu_cach * 20)))
            can_sua.append(f"Đặt khoảng cách sau đoạn {toi_thieu_cach} pt")

        # --- Thụt đầu dòng ---
        thut = doan_da_doc.thut_dau_dong_cm
        if (
            thut_cho_phep
            and thut is not None
            and thut > 0
            and len(doan_da_doc.van_ban.strip()) > 80
            and not any(abs(thut - m) <= dung_sai for m in thut_cho_phep)
        ):
            moi = min(thut_cho_phep, key=lambda m: abs(m - thut))
            dat_the_ppr(ppr, "ind").set(q("firstLine"), str(cm_sang_twip(moi)))
            can_sua.append(
                f"Đặt thụt đầu dòng về {moi:g} cm (trước đó {thut:.2f} cm)"
            )

        if not can_sua:
            return

        self._gan_dau_vet_ppr(ppr, ppr_cu)
        for mo_ta in can_sua:
            self._ghi(mo_ta)

    # ------------------------------------------------------------------
    # 3. Sửa chữ trong đoạn — cụm từ cố định và số 0 đứng trước ngày tháng
    # ------------------------------------------------------------------
    def _sua_van_ban_trong_doan(self, p, ma_thanh_phan: str | None = None) -> None:
        for r in list(cac_run_trong_doan(p)):
            cac_the_t = r.findall(q("t"))
            if len(cac_the_t) != 1:
                continue  # run phức tạp, bỏ qua cho an toàn

            van_ban = cac_the_t[0].text or ""
            if not van_ban.strip():
                continue

            cac_thay_the = self._tim_cho_can_thay(van_ban, ma_thanh_phan)
            if not cac_thay_the:
                continue

            self._tach_run_theo_thay_the(p, r, van_ban, cac_thay_the)

    def _tim_cho_can_thay(
        self, van_ban: str, ma_thanh_phan: str | None = None
    ) -> list[tuple[int, int, str, str]]:
        """
        Trả về danh sách (vị trí đầu, vị trí cuối, chữ mới, mô tả).
        Các vùng không được chồng lấn nhau.
        """
        tim_thay: list[tuple[int, int, str, str]] = []

        # --- Ký tự Kirin / Hy Lạp trà trộn trong chữ Latin ---
        #
        # Chỉ sửa ở số ký hiệu và căn cứ, ĐÚNG BẰNG phạm vi mà bộ kiểm tra soi.
        # Nếu bộ sửa động vào chỗ bộ kiểm tra không báo thì người dùng nhận về
        # một thay đổi không có dòng nào giải thích — mất lòng tin ngay.
        # Ngoài hai thành phần này, chữ nước ngoài trong nội dung là hợp lệ.
        if ma_thanh_phan in (SO_KY_HIEU, CAN_CU):
            for vi_tri, ky_tu, _ten in tim_dong_tu(van_ban):
                tim_thay.append(
                    (
                        vi_tri,
                        vi_tri + 1,
                        DONG_TU[ky_tu],
                        f"Thay ký tự lạ “{ky_tu}” bằng chữ “{DONG_TU[ky_tu]}”",
                    )
                )

        # --- Cụm từ cố định ---
        for muc in self.qt.cum_tu_co_dinh:
            sai = muc.get("sai")
            dung = muc.get("dung")
            if not sai or not dung or not muc.get("muc_do") or sai == dung:
                continue
            # Bỏ qua trường hợp chuỗi sai nằm lọt trong chuỗi đúng
            if sai.lower() in dung.lower():
                continue

            # Ranh giới từ ở hai đầu, cùng lý do như bên bộ kiểm tra:
            # không có nó thì "căn cư" khớp vào giữa "căn cước".
            for khop in re.finditer(
                rf"\b{re.escape(sai)}\b", van_ban, re.IGNORECASE
            ):
                tim_thay.append(
                    (
                        khop.start(),
                        khop.end(),
                        giu_kieu_hoa(khop.group(0), dung),
                        f"Sửa “{sai}” thành “{dung}”",
                    )
                )

        # --- Số 0 đứng trước ngày và tháng ---
        cf_ngay = self.qt.ngay_thang
        bat_buoc = cf_ngay.get("bat_buoc_so_0_dau", {})
        nguong_ngay = bat_buoc.get("ngay_nho_hon", 10)
        nguong_thang = bat_buoc.get("thang_nho_hon", 3)

        mau = re.compile(
            r"(ngày\s+)(\d{1,2})(\s+tháng\s+)(\d{1,2})", re.IGNORECASE
        )
        for khop in mau.finditer(van_ban):
            ngay_txt, thang_txt = khop.group(2), khop.group(4)
            ngay_moi = ngay_txt
            thang_moi = thang_txt
            if int(ngay_txt) < nguong_ngay and not ngay_txt.startswith("0"):
                ngay_moi = f"0{int(ngay_txt)}"
            if int(thang_txt) < nguong_thang and not thang_txt.startswith("0"):
                thang_moi = f"0{int(thang_txt)}"
            if ngay_moi == ngay_txt and thang_moi == thang_txt:
                continue

            moi = f"{khop.group(1)}{ngay_moi}{khop.group(3)}{thang_moi}"
            tim_thay.append(
                (
                    khop.start(),
                    khop.end(),
                    moi,
                    "Thêm số 0 đứng trước ngày hoặc tháng",
                )
            )

        # --- Dấu câu và khoảng trắng ---
        # Chỉ áp các quy tắc có khai báo chuỗi thay thế trong cấu hình.
        for quy_tac in self.cf_chinh_ta.get("dau_cau", []):
            thay_the = quy_tac.get("thay_the")
            if not thay_the:
                continue
            try:
                bien_dich = re.compile(quy_tac["mau"])
            except re.error:
                continue

            for khop in bien_dich.finditer(van_ban):
                moi = khop.expand(thay_the)
                if moi == khop.group(0):
                    continue
                tim_thay.append(
                    (khop.start(), khop.end(), moi, quy_tac["thong_bao"])
                )

        # Loại bỏ vùng chồng lấn, giữ vùng xuất hiện trước
        tim_thay.sort(key=lambda x: x[0])
        khong_chong: list[tuple[int, int, str, str]] = []
        het_vung = -1
        for vung in tim_thay:
            if vung[0] >= het_vung:
                khong_chong.append(vung)
                het_vung = vung[1]
        return khong_chong

    def _tach_run_theo_thay_the(
        self,
        p,
        run_goc,
        van_ban: str,
        cac_thay_the: list[tuple[int, int, str, str]],
    ) -> None:
        """
        Thay run gốc bằng chuỗi: phần giữ nguyên, w:del chữ cũ, w:ins chữ mới…

        Word hiển thị đúng dạng gạch bỏ chữ cũ và gạch chân chữ mới, người dùng
        bấm chuột phải là chấp nhận hoặc từ chối được từng chỗ.
        """
        rpr_goc = run_goc.find(q("rPr"))
        cac_the_moi: list = []
        vi_tri = 0

        def tao_run(noi_dung: str, la_xoa: bool = False):
            r = etree.Element(q("r"))
            if rpr_goc is not None:
                r.append(copy.deepcopy(rpr_goc))
            t = etree.SubElement(r, q("delText") if la_xoa else q("t"))
            t.text = noi_dung
            t.set(
                "{http://www.w3.org/XML/1998/namespace}space", "preserve"
            )
            return r

        for bat_dau, ket_thuc, chu_moi, mo_ta in cac_thay_the:
            if bat_dau > vi_tri:
                cac_the_moi.append(tao_run(van_ban[vi_tri:bat_dau]))

            chu_cu = van_ban[bat_dau:ket_thuc]

            if self.theo_doi:
                xoa = etree.Element(q("del"))
                xoa.set(q("id"), self.bo_dem.tiep())
                xoa.set(q("author"), TAC_GIA)
                xoa.set(q("date"), self.thoi_diem)
                xoa.append(tao_run(chu_cu, la_xoa=True))
                cac_the_moi.append(xoa)

                them = etree.Element(q("ins"))
                them.set(q("id"), self.bo_dem.tiep())
                them.set(q("author"), TAC_GIA)
                them.set(q("date"), self.thoi_diem)
                them.append(tao_run(chu_moi))
                cac_the_moi.append(them)
            else:
                cac_the_moi.append(tao_run(chu_moi))

            self._ghi(mo_ta)
            vi_tri = ket_thuc

        if vi_tri < len(van_ban):
            cac_the_moi.append(tao_run(van_ban[vi_tri:]))

        cha = run_goc.getparent()
        vi_tri_run = list(cha).index(run_goc)
        for lech, the in enumerate(cac_the_moi):
            cha.insert(vi_tri_run + lech, the)
        cha.remove(run_goc)

    # ------------------------------------------------------------------
    def _gan_dau_vet_rpr(self, rpr, rpr_cu) -> None:
        if self.theo_doi:
            ghi_dau_vet_rpr(rpr, rpr_cu, TAC_GIA, self.thoi_diem, self.bo_dem)

    def _gan_dau_vet_ppr(self, ppr, ppr_cu) -> None:
        if self.theo_doi:
            ghi_dau_vet_ppr(ppr, ppr_cu, TAC_GIA, self.thoi_diem, self.bo_dem)

    # ------------------------------------------------------------------
    def _ghi_nhan_viec_phai_sua_tay(self) -> None:
        """
        Những loại lỗi máy cố ý không tự sửa, kèm lý do.
        Danh sách này hiển thị cạnh nút tải file để người dùng biết còn việc gì.
        """
        self.kq.phai_sua_tay = [
            "Số và ký hiệu văn bản — phải do người soạn đặt lại cho đúng "
            "loại văn bản và cơ quan ban hành",
            "Thứ tự các căn cứ pháp lý — máy đảo dòng có thể làm sai ý, "
            "người soạn tự sắp lại theo thang bậc hiệu lực",
            "Nội dung không phải căn cứ pháp lý bị đưa vào phần Căn cứ — "
            "phải chuyển xuống thân văn bản",
            "Tên đơn vị khác lọt vào văn bản — phải kiểm tra xem là nhầm "
            "do sao chép mẫu hay thực sự cần viện dẫn",
            "Cơ quan đã giải thể — phải thay bằng cơ quan kế thừa đúng "
            "chức năng, không thay máy móc được",
            "Đánh số trang ở phần đầu trang — cần đặt trong Word",
        ]


def sua_docx(
    duong_dan_vao: Path,
    duong_dan_ra: Path,
    tai_lieu: TaiLieu,
    thanh_phan: dict[int, ThanhPhanNhanDien],
    quy_tac: BoQuyTac,
    cau_hinh_chinh_ta: dict | None = None,
    theo_doi_thay_doi: bool = True,
) -> KetQuaSua:
    bo_sua = BoSuaDocx(
        duong_dan_vao, tai_lieu, thanh_phan, quy_tac, cau_hinh_chinh_ta
    )
    return bo_sua.sua(duong_dan_ra, theo_doi_thay_doi=theo_doi_thay_doi)
