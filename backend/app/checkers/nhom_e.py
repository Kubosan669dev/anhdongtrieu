"""
Nhóm E — Dấu độ mật và dữ liệu cá nhân.

Vì hệ thống không gửi gì ra ngoài, nhóm này không còn vai trò chặn dữ liệu
rời khỏi máy. Vai trò mới là **nhắc người soạn thảo**: văn bản này có chứa
thông tin cần cân nhắc trước khi gửi đi nơi khác hoặc đăng công khai.

Cách chống báo nhầm: mỗi loại dữ liệu có hai mức tin cậy. Dãy số nằm gần một
từ khóa ngữ cảnh ("số căn cước", "số tài khoản") thì gần như chắc chắn đúng.
Dãy số trơ trọi thì có thể chỉ là số quyết định hay số tiền, nên hoặc hạ
xuống mức nhắc nhở kèm cờ cần người xác nhận, hoặc bỏ qua hẳn.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..docs.docx_reader import TaiLieu
from ..models import Loi, MucDo, Nhom, ViTri

MUC_DO_TU_CHUOI = {
    "nghiêm trọng": MucDo.NGHIEM_TRONG,
    "cần sửa": MucDo.CAN_SUA,
    "nhắc nhở": MucDo.NHAC_NHO,
}


def _cat_ngan(chuoi: str, do_dai: int = 100) -> str:
    chuoi = " ".join(chuoi.split())
    return chuoi if len(chuoi) <= do_dai else chuoi[: do_dai - 1] + "…"


def _che(chuoi: str) -> str:
    """
    Che bớt giá trị khi hiển thị trong báo cáo.

    Báo cáo có thể được chụp màn hình gửi cho người khác, nên bản thân báo cáo
    cũng không nên phơi ra nguyên vẹn số căn cước hay số tài khoản.
    """
    if len(chuoi) <= 4:
        return "*" * len(chuoi)
    giu_dau = 3 if len(chuoi) > 8 else 2
    return chuoi[:giu_dau] + "*" * (len(chuoi) - giu_dau - 2) + chuoi[-2:]


@dataclass
class _PhatHien:
    ma: str
    ten: str
    gia_tri: str
    chi_so_doan: int
    van_ban_doan: str
    co_ngu_canh: bool


class KiemTraNhayCam:
    def __init__(self, tai_lieu: TaiLieu, cau_hinh: dict):
        self.tai_lieu = tai_lieu
        self.cf = cau_hinh
        self.cac_loi: list[Loi] = []

    def chay(self) -> list[Loi]:
        self._kiem_tra_do_mat()
        self._kiem_tra_du_lieu_ca_nhan()
        return self.cac_loi

    # ------------------------------------------------------------------
    # 1. Dấu độ mật
    # ------------------------------------------------------------------
    def _kiem_tra_do_mat(self) -> None:
        cf = self.cf.get("do_mat", {})
        mau = cf.get("mau_nhan_dien")
        if not mau:
            return

        bo_qua = [t.lower() for t in cf.get("bo_qua_khi_nam_trong", [])]
        muc_do_theo_tu = {
            m["tu_khoa"]: MUC_DO_TU_CHUOI.get(
                m.get("muc_do", "nghiêm trọng"), MucDo.NGHIEM_TRONG
            )
            for m in cf.get("cac_muc", [])
        }

        bien_dich = re.compile(mau)

        for chi_so, doan in enumerate(self.tai_lieu.cac_doan):
            if doan.la_dong_trong:
                continue

            noi_dung_thuong = doan.van_ban.lower()
            if any(t in noi_dung_thuong for t in bo_qua):
                continue

            khop = bien_dich.search(doan.van_ban)
            if not khop:
                continue

            tu = khop.group(1)
            self.cac_loi.append(
                Loi(
                    ma="E.do_mat",
                    nhom=Nhom.E_NHAY_CAM,
                    muc_do=muc_do_theo_tu.get(tu, MucDo.NGHIEM_TRONG),
                    tieu_de=f"Văn bản có dấu chỉ độ mật: {tu}",
                    mo_ta=(
                        f"Phát hiện dấu chỉ độ mật “{tu}”. Văn bản mật phải "
                        f"được quản lý, sao chụp, gửi nhận và lưu trữ theo chế "
                        f"độ riêng — không gửi qua thư điện tử thông thường, "
                        f"không đăng lên cổng thông tin, không sao chụp tùy tiện."
                    ),
                    goi_y=(
                        "Kiểm tra lại quy trình xử lý văn bản mật của cơ quan "
                        "trước khi chuyển tiếp. Nếu đây không phải văn bản mật "
                        "thì bỏ dấu chỉ độ mật đi."
                    ),
                    can_cu_quy_dinh="Luật Bảo vệ bí mật nhà nước năm 2018",
                    vi_tri=ViTri(
                        chi_so_doan=chi_so,
                        trich_doan=_cat_ngan(doan.van_ban),
                    ),
                    can_nguoi_xac_nhan=True,
                )
            )
            return  # một cảnh báo cho cả văn bản là đủ

    # ------------------------------------------------------------------
    # 2. Dữ liệu cá nhân
    # ------------------------------------------------------------------
    def _kiem_tra_du_lieu_ca_nhan(self) -> None:
        cac_quy_tac = self.cf.get("du_lieu_ca_nhan", [])
        khoang_cach = self.cf.get("khoang_cach_ngu_canh", 60)
        nguong_gop = self.cf.get("nguong_gop", 3)

        gom: dict[str, list[_PhatHien]] = {}

        for quy_tac in cac_quy_tac:
            try:
                bien_dich = re.compile(quy_tac["mau"], re.IGNORECASE)
            except re.error:
                continue

            tu_khoa = [t.lower() for t in quy_tac.get("tu_khoa_ngu_canh", [])]

            for chi_so, doan in enumerate(self.tai_lieu.cac_doan):
                if doan.la_dong_trong:
                    continue

                van_ban = doan.van_ban
                thuong = van_ban.lower()

                for khop in bien_dich.finditer(van_ban):
                    co_ngu_canh = self._co_tu_khoa_gan(
                        thuong, tu_khoa, khop.start(), khoang_cach
                    )

                    # Không có ngữ cảnh và quy tắc không cho báo trơ trọi
                    if not co_ngu_canh and not quy_tac.get(
                        "muc_do_khong_ngu_canh"
                    ):
                        continue

                    gom.setdefault(quy_tac["ma"], []).append(
                        _PhatHien(
                            ma=quy_tac["ma"],
                            ten=quy_tac["ten"],
                            gia_tri=khop.group(0),
                            chi_so_doan=chi_so,
                            van_ban_doan=van_ban,
                            co_ngu_canh=co_ngu_canh,
                        )
                    )

        for ma, danh_sach in gom.items():
            quy_tac = next(q for q in cac_quy_tac if q["ma"] == ma)
            self._xuat_loi(quy_tac, danh_sach, nguong_gop)

    @staticmethod
    def _co_tu_khoa_gan(
        van_ban_thuong: str,
        tu_khoa: list[str],
        vi_tri: int,
        khoang_cach: int,
    ) -> bool:
        if not tu_khoa:
            return True  # quy tắc tự mang ngữ cảnh trong mẫu nhận dạng
        dau = max(0, vi_tri - khoang_cach)
        vung = van_ban_thuong[dau : vi_tri + khoang_cach]
        return any(t in vung for t in tu_khoa)

    def _xuat_loi(
        self, quy_tac: dict, danh_sach: list[_PhatHien], nguong_gop: int
    ) -> None:
        co_ngu_canh = any(p.co_ngu_canh for p in danh_sach)
        khoa_muc_do = (
            "muc_do" if co_ngu_canh else "muc_do_khong_ngu_canh"
        )
        muc_do = MUC_DO_TU_CHUOI.get(
            quy_tac.get(khoa_muc_do) or "nhắc nhở", MucDo.NHAC_NHO
        )

        dau_tien = danh_sach[0]
        so_luong = len(danh_sach)
        cac_gia_tri = ", ".join(_che(p.gia_tri) for p in danh_sach[:nguong_gop])
        phan_du = (
            f" và {so_luong - nguong_gop} chỗ khác"
            if so_luong > nguong_gop
            else ""
        )

        mo_ta = (
            f"Tìm thấy {so_luong} chỗ chứa {quy_tac['ten'].lower()}: "
            f"{cac_gia_tri}{phan_du}."
        )
        if not co_ngu_canh:
            mo_ta += (
                " Không có từ khóa đi kèm nên có thể chỉ là dãy số thường — "
                "đề nghị xem lại."
            )

        self.cac_loi.append(
            Loi(
                ma=f"E.{quy_tac['ma']}",
                nhom=Nhom.E_NHAY_CAM,
                muc_do=muc_do,
                tieu_de=f"Văn bản chứa {quy_tac['ten'].lower()}",
                mo_ta=mo_ta,
                goi_y=quy_tac.get("goi_y"),
                can_cu_quy_dinh=(
                    "Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân"
                ),
                vi_tri=ViTri(
                    chi_so_doan=dau_tien.chi_so_doan,
                    trich_doan=_cat_ngan(dau_tien.van_ban_doan),
                ),
                can_nguoi_xac_nhan=not co_ngu_canh,
            )
        )


def kiem_tra_nhay_cam(tai_lieu: TaiLieu, cau_hinh: dict) -> list[Loi]:
    return KiemTraNhayCam(tai_lieu, cau_hinh).chay()
