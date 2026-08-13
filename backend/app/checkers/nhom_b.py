"""
Nhóm B — Chính tả và hành văn, kiểm tra toàn văn.

Năm tầng, xếp theo độ chắc chắn giảm dần. Tầng càng dưới càng dễ báo nhầm nên
càng phải thận trọng — tầng cuối luôn gắn cờ "cần người xác nhận".

  1. Dấu câu và khoảng trắng   — chính xác tuyệt đối, và là nhóm lỗi phổ biến
                                 nhất trong văn bản thật
  2. Lặp từ                    — chính xác tuyệt đối
  3. Thiếu dấu tiếng Việt      — tra bảng, độ chắc chắn cao
  4. Viết hoa danh từ riêng    — tra bảng, độ chắc chắn cao
  5. Âm tiết sai cấu trúc      — suy ra từ quy tắc, cần người xác nhận

Nguyên tắc xuyên suốt: **thà bỏ sót còn hơn báo nhầm**. Một công cụ báo nhầm
vài lần là người dùng tắt tính năng, và khi đó nó bỏ sót 100%.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from ..docs.components import NOI_DUNG, ThanhPhanNhanDien
from ..docs.docx_reader import TaiLieu
from ..docs.tieng_viet import (
    BoKiemAmTiet,
    bo_dau_hoan_toan,
    co_dau_tieng_viet,
    tach_am_tiet,
)
from ..models import Loi, MucDo, Nhom, ViTri

MUC_DO_TU_CHUOI = {
    "nghiêm trọng": MucDo.NGHIEM_TRONG,
    "cần sửa": MucDo.CAN_SUA,
    "nhắc nhở": MucDo.NHAC_NHO,
}

NGUONG_LIET_KE = 4  # số ví dụ tối đa nêu trong một cảnh báo gộp

MAU_SO_LA_MA = re.compile(r"^[IVXLCDM]+$")
MAU_LAP_TU = re.compile(r"\b([^\W\d_]{2,})\s+\1\b", re.IGNORECASE | re.UNICODE)

# Viết tắt hay đứng trước dấu chấm, không tính là hết câu
VIET_TAT_TRUOC_CHAM = {
    "tp", "tt", "nđ", "qđ", "ttr", "bc", "kh", "tb", "bb", "gm", "cp",
    "ubnd", "hđnd", "vt", "stt", "đc", "v", "vv", "tr", "gs", "ts", "ths",
}


@dataclass
class _ViPham:
    doan: int
    trich: str
    chi_tiet: str = ""


@dataclass
class _NhomViPham:
    ma: str
    tieu_de: str
    mo_ta_chung: str
    goi_y: str | None
    muc_do: MucDo
    can_xac_nhan: bool = False
    tu_sua_duoc: bool = False
    can_cu: str = "Quy tắc chính tả và trình bày tiếng Việt"
    cac_vi_pham: list[_ViPham] = field(default_factory=list)


class KiemTraChinhTa:
    def __init__(
        self,
        tai_lieu: TaiLieu,
        thanh_phan: dict[int, ThanhPhanNhanDien],
        cau_hinh: dict,
        tu_dien_rieng: list[str] | None = None,
    ):
        self.tai_lieu = tai_lieu
        self.thanh_phan = thanh_phan
        self.cf = cau_hinh
        self.gom: dict[str, _NhomViPham] = {}

        self.bo_kiem_am_tiet = BoKiemAmTiet(
            cau_hinh.get("am_dau", []), cau_hinh.get("van", [])
        )

        # Từ điển riêng của địa phương: tên xã phường, thuật ngữ nghiệp vụ.
        # Tách thành từng âm tiết vì bộ kiểm chạy ở mức âm tiết.
        self.am_tiet_cho_phep: set[str] = set()
        for cum in tu_dien_rieng or []:
            for am_tiet, _ in tach_am_tiet(cum):
                self.am_tiet_cho_phep.add(am_tiet.lower())

        bo_qua = cau_hinh.get("bo_qua", {})
        self.tu_nuoc_ngoai = {
            t.lower() for t in bo_qua.get("tu_nuoc_ngoai", [])
        }
        self.bo_qua_viet_tat = bo_qua.get("viet_tat_hoa_toan_bo", True)
        self.bo_qua_hoa_xen_ke = bo_qua.get("viet_tat_hoa_xen_ke", True)
        self.bo_qua_so_la_ma = bo_qua.get("so_la_ma", True)
        self.do_dai_toi_thieu = bo_qua.get("do_dai_toi_thieu", 2)

    # ------------------------------------------------------------------
    def chay(self) -> list[Loi]:
        for chi_so, doan in enumerate(self.tai_lieu.cac_doan):
            if doan.la_dong_trong:
                continue
            van_ban = doan.van_ban

            self._kiem_dau_cau(chi_so, van_ban)
            self._kiem_lap_tu(chi_so, van_ban)

            # Tầng thiếu dấu chạy TRƯỚC và trả về các vùng nó đã bắt.
            # Tầng âm tiết bỏ qua các vùng đó, nếu không thì "quyet dinh"
            # bị báo hai lần: một lần chính xác kèm cách sửa, một lần
            # chung chung — người dùng phải đọc hai cảnh báo cho cùng một lỗi.
            vung_da_bat = self._kiem_thieu_dau(chi_so, van_ban)

            self._kiem_viet_hoa(chi_so, van_ban)
            self._kiem_am_tiet(chi_so, van_ban, vung_da_bat)

        self._kiem_hoa_dau_cau()
        return self._xuat_loi()

    # ------------------------------------------------------------------
    def _them(
        self,
        nhom: _NhomViPham,
        doan: int,
        trich: str,
        chi_tiet: str = "",
    ) -> None:
        muc = self.gom.setdefault(nhom.ma, nhom)
        muc.cac_vi_pham.append(_ViPham(doan=doan, trich=trich, chi_tiet=chi_tiet))

    # ------------------------------------------------------------------
    # 1. Dấu câu và khoảng trắng
    # ------------------------------------------------------------------
    def _kiem_dau_cau(self, chi_so: int, van_ban: str) -> None:
        for quy_tac in self.cf.get("dau_cau", []):
            try:
                bien_dich = re.compile(quy_tac["mau"])
            except re.error:
                continue

            for khop in bien_dich.finditer(van_ban):
                self._them(
                    _NhomViPham(
                        ma=f"B.dau_cau.{quy_tac['ma']}",
                        tieu_de=quy_tac["thong_bao"],
                        mo_ta_chung=quy_tac["thong_bao"],
                        goi_y=quy_tac.get("goi_y"),
                        muc_do=MUC_DO_TU_CHUOI.get(
                            quy_tac.get("muc_do", "nhắc nhở"), MucDo.NHAC_NHO
                        ),
                        # Quy tắc nào có chuỗi thay thế thì bộ sửa file
                        # xử lý được — một nguồn sự thật duy nhất,
                        # không khai báo trùng ở hai nơi rồi lệch nhau.
                        tu_sua_duoc=bool(quy_tac.get("thay_the")),
                        can_cu="Quy tắc trình bày dấu câu tiếng Việt",
                    ),
                    chi_so,
                    self._boi_canh(van_ban, khop.start(), khop.end()),
                )

    @staticmethod
    def _boi_canh(van_ban: str, bat_dau: int, ket_thuc: int, rong: int = 28) -> str:
        """Cắt lấy đoạn xung quanh chỗ sai, có dấu … nếu bị cắt."""
        dau = max(0, bat_dau - rong)
        cuoi = min(len(van_ban), ket_thuc + rong)
        manh = van_ban[dau:cuoi].replace("\n", " ")
        return ("…" if dau > 0 else "") + manh + ("…" if cuoi < len(van_ban) else "")

    # ------------------------------------------------------------------
    # 2. Lặp từ
    # ------------------------------------------------------------------
    def _kiem_lap_tu(self, chi_so: int, van_ban: str) -> None:
        cf = self.cf.get("lap_tu", {})
        if not cf.get("bat"):
            return
        cho_phep = {t.lower() for t in cf.get("cho_phep_lap", [])}

        for khop in MAU_LAP_TU.finditer(van_ban):
            tu = khop.group(1).lower()
            if tu in cho_phep:
                continue
            self._them(
                _NhomViPham(
                    ma="B.lap_tu",
                    tieu_de="Lặp từ",
                    mo_ta_chung="Có từ bị viết lặp hai lần liền nhau",
                    goi_y="Xóa bớt một từ.",
                    muc_do=MUC_DO_TU_CHUOI.get(
                        cf.get("muc_do", "cần sửa"), MucDo.CAN_SUA
                    ),
                    tu_sua_duoc=False,
                    can_cu="Quy tắc hành văn",
                ),
                chi_so,
                self._boi_canh(van_ban, khop.start(), khop.end()),
                chi_tiet=f"“{khop.group(0)}”",
            )

    # ------------------------------------------------------------------
    # 3. Thiếu dấu tiếng Việt
    # ------------------------------------------------------------------
    def _kiem_thieu_dau(
        self, chi_so: int, van_ban: str
    ) -> list[tuple[int, int]]:
        """Trả về các vùng ký tự đã bắt, để tầng âm tiết không báo trùng."""
        cf = self.cf.get("thieu_dau", {})
        if not cf.get("bat"):
            return []

        bang_tra = cf.get("bang_tra", {})
        muc_do = MUC_DO_TU_CHUOI.get(cf.get("muc_do", "cần sửa"), MucDo.CAN_SUA)
        vung_da_bat: list[tuple[int, int]] = []

        for khong_dau, co_dau in bang_tra.items():
            mau = re.compile(rf"\b{re.escape(khong_dau)}\b", re.IGNORECASE)
            for khop in mau.finditer(van_ban):
                # Chỉ báo khi đoạn văn bản khớp thật sự không có dấu.
                # Nếu văn bản đã viết đúng thì mẫu không khớp, nên đến được
                # đây nghĩa là đúng là thiếu dấu.
                if co_dau_tieng_viet(khop.group(0)):
                    continue
                vung_da_bat.append((khop.start(), khop.end()))
                self._them(
                    _NhomViPham(
                        ma="B.thieu_dau",
                        tieu_de="Thiếu dấu tiếng Việt",
                        mo_ta_chung=(
                            "Có cụm từ viết không dấu, nhiều khả năng do gõ "
                            "khi chưa bật bộ gõ tiếng Việt"
                        ),
                        goi_y="Gõ lại có dấu đầy đủ.",
                        muc_do=muc_do,
                        tu_sua_duoc=False,
                        can_cu="Nghị định 30/2020/NĐ-CP, Phụ lục I, mục II.3",
                    ),
                    chi_so,
                    self._boi_canh(van_ban, khop.start(), khop.end()),
                    chi_tiet=f"“{khop.group(0)}” → “{co_dau}”",
                )

        return vung_da_bat

    # ------------------------------------------------------------------
    # 4. Viết hoa danh từ riêng
    # ------------------------------------------------------------------
    def _kiem_viet_hoa(self, chi_so: int, van_ban: str) -> None:
        cf = self.cf.get("viet_hoa", {})
        muc_do = MUC_DO_TU_CHUOI.get(cf.get("muc_do", "nhắc nhở"), MucDo.NHAC_NHO)

        for cum in cf.get("bat_buoc_hoa", []):
            # Tìm dạng viết thường của cụm bắt buộc viết hoa
            mau = re.compile(rf"\b{re.escape(cum.lower())}\b")
            for khop in mau.finditer(van_ban):
                if khop.group(0) == cum:
                    continue
                self._them(
                    _NhomViPham(
                        ma="B.viet_hoa",
                        tieu_de="Danh từ riêng chưa viết hoa",
                        mo_ta_chung=(
                            "Có tên cơ quan hoặc danh từ riêng đang viết thường"
                        ),
                        goi_y="Viết hoa chữ cái đầu theo Phụ lục II.",
                        muc_do=muc_do,
                        tu_sua_duoc=False,
                        can_cu="Nghị định 30/2020/NĐ-CP, Phụ lục II",
                    ),
                    chi_so,
                    self._boi_canh(van_ban, khop.start(), khop.end()),
                    chi_tiet=f"“{khop.group(0)}” → “{cum}”",
                )

    # ------------------------------------------------------------------
    # 5. Âm tiết sai cấu trúc
    # ------------------------------------------------------------------
    def _kiem_am_tiet(
        self,
        chi_so: int,
        van_ban: str,
        vung_da_bat: list[tuple[int, int]],
    ) -> None:
        for am_tiet, vi_tri in tach_am_tiet(van_ban):
            if any(
                dau <= vi_tri < cuoi for dau, cuoi in vung_da_bat
            ):
                continue  # tầng thiếu dấu đã báo chỗ này rồi
            if self._bo_qua_am_tiet(am_tiet):
                continue
            if self.bo_kiem_am_tiet.hop_le(am_tiet):
                continue

            self._them(
                _NhomViPham(
                    ma="B.am_tiet",
                    tieu_de="Từ có thể viết sai",
                    mo_ta_chung=(
                        "Có cụm chữ không khớp cấu trúc âm tiết tiếng Việt. "
                        "Thường là lỗi gõ, nhưng cũng có thể là tên riêng hoặc "
                        "từ chuyên ngành mà hệ thống chưa biết"
                    ),
                    goi_y=(
                        "Kiểm tra lại cách viết. Nếu đây là từ đúng, bấm "
                        "“Báo nhầm” để hệ thống bổ sung vào từ điển riêng "
                        "của phường."
                    ),
                    muc_do=MucDo.NHAC_NHO,
                    can_xac_nhan=True,
                    tu_sua_duoc=False,
                    can_cu="Cấu trúc âm tiết tiếng Việt",
                ),
                chi_so,
                self._boi_canh(van_ban, vi_tri, vi_tri + len(am_tiet)),
                chi_tiet=f"“{am_tiet}”",
            )

    def _bo_qua_am_tiet(self, am_tiet: str) -> bool:
        if len(am_tiet) < self.do_dai_toi_thieu:
            return True
        thuong = am_tiet.lower()
        if thuong in self.am_tiet_cho_phep or thuong in self.tu_nuoc_ngoai:
            return True
        # Viết hoa toàn bộ coi là viết tắt: UBND, HĐND, NĐ
        if self.bo_qua_viet_tat and am_tiet.isupper():
            return True
        # Viết tắt có chữ hoa xen chữ thường: TTr, TTg, ThS.
        # Danh từ riêng tiếng Việt chỉ có một chữ hoa ở đầu nên không lọt.
        if (
            self.bo_qua_hoa_xen_ke
            and sum(1 for c in am_tiet if c.isupper()) >= 2
        ):
            return True
        if self.bo_qua_so_la_ma and MAU_SO_LA_MA.match(am_tiet):
            return True
        # Cụm toàn ASCII không dấu để tầng "thiếu dấu" xử lý,
        # tránh báo hai lần cùng một chỗ
        if not co_dau_tieng_viet(am_tiet) and bo_dau_hoan_toan(
            am_tiet
        ) == am_tiet:
            return self._la_tu_ascii_thong_thuong(thuong)
        return False

    def _la_tu_ascii_thong_thuong(self, thuong: str) -> bool:
        """
        Cụm chữ không dấu: bỏ qua nếu bản thân nó vẫn là âm tiết hợp lệ
        (ví dụ "cho", "ban", "khong" — có thể là từ đúng hoặc từ thiếu dấu,
        tầng thiếu dấu lo). Chỉ giữ lại để báo khi nó không hợp lệ ở mọi cách.
        """
        return self.bo_kiem_am_tiet.hop_le(thuong)

    # ------------------------------------------------------------------
    # 6. Viết hoa sau dấu chấm — chỉ xét phần nội dung
    # ------------------------------------------------------------------
    def _kiem_hoa_dau_cau(self) -> None:
        cf = self.cf.get("viet_hoa", {})
        if not cf.get("dau_cau_bat"):
            return

        mau = re.compile(r"([^\W\d_]*)([.!?])\s+([^\W\d_])", re.UNICODE)

        for chi_so, nhan_dien in self.thanh_phan.items():
            if nhan_dien.ma_thanh_phan != NOI_DUNG:
                continue
            doan = self.tai_lieu.cac_doan[chi_so]
            if doan.la_dong_trong or doan.trong_bang:
                continue

            van_ban = doan.van_ban
            for khop in mau.finditer(van_ban):
                tu_truoc, _, chu_sau = khop.groups()
                if not chu_sau.islower():
                    continue
                # Bỏ qua khi dấu chấm thuộc về một chữ viết tắt
                if tu_truoc.lower() in VIET_TAT_TRUOC_CHAM:
                    continue
                # Bỏ qua khi trước dấu chấm là chữ hoa đơn lẻ, ví dụ "A."
                if len(tu_truoc) == 1 and tu_truoc.isupper():
                    continue

                self._them(
                    _NhomViPham(
                        ma="B.hoa_dau_cau",
                        tieu_de="Chữ đầu câu chưa viết hoa",
                        mo_ta_chung="Sau dấu kết thúc câu, chữ đầu phải viết hoa",
                        goi_y="Viết hoa chữ cái đầu câu.",
                        muc_do=MUC_DO_TU_CHUOI.get(
                            cf.get("muc_do", "nhắc nhở"), MucDo.NHAC_NHO
                        ),
                        can_xac_nhan=True,
                        tu_sua_duoc=False,
                        can_cu="Nghị định 30/2020/NĐ-CP, Phụ lục II",
                    ),
                    chi_so,
                    self._boi_canh(van_ban, khop.start(), khop.end()),
                )

    # ------------------------------------------------------------------
    # Gộp và xuất
    # ------------------------------------------------------------------
    def _xuat_loi(self) -> list[Loi]:
        cac_loi: list[Loi] = []

        for nhom in self.gom.values():
            if not nhom.cac_vi_pham:
                continue

            so_luong = len(nhom.cac_vi_pham)
            dau_tien = nhom.cac_vi_pham[0]

            cac_chi_tiet = [v.chi_tiet for v in nhom.cac_vi_pham if v.chi_tiet]
            phan_vi_du = ""
            if cac_chi_tiet:
                mau_ke = "; ".join(dict.fromkeys(cac_chi_tiet[:NGUONG_LIET_KE]))
                con_lai = len(set(cac_chi_tiet)) - NGUONG_LIET_KE
                phan_vi_du = f" — {mau_ke}" + (
                    f" và {con_lai} chỗ khác" if con_lai > 0 else ""
                )

            so_doan = len({v.doan for v in nhom.cac_vi_pham})
            phan_so_luong = (
                ""
                if so_luong == 1
                else f" ({so_luong} chỗ ở {so_doan} đoạn)"
            )

            cac_loi.append(
                Loi(
                    ma=nhom.ma,
                    nhom=Nhom.B_CHINH_TA,
                    muc_do=nhom.muc_do,
                    tieu_de=nhom.tieu_de,
                    mo_ta=f"{nhom.mo_ta_chung}{phan_so_luong}{phan_vi_du}.",
                    goi_y=nhom.goi_y,
                    can_cu_quy_dinh=nhom.can_cu,
                    vi_tri=ViTri(
                        chi_so_doan=dau_tien.doan,
                        trich_doan=dau_tien.trich,
                    ),
                    can_nguoi_xac_nhan=nhom.can_xac_nhan,
                    tu_sua_duoc=nhom.tu_sua_duoc,
                )
            )

        return cac_loi


def kiem_tra_chinh_ta(
    tai_lieu: TaiLieu,
    thanh_phan: dict[int, ThanhPhanNhanDien],
    cau_hinh: dict,
    tu_dien_rieng: list[str] | None = None,
) -> list[Loi]:
    return KiemTraChinhTa(
        tai_lieu, thanh_phan, cau_hinh, tu_dien_rieng
    ).chay()
