"""
Nhóm A — Kiểm tra thể thức và kỹ thuật trình bày.

Toàn bộ nhóm này chạy bằng mã lập trình, đọc số đo thật trong file, KHÔNG dùng
mô hình ngôn ngữ. Kết quả là tất định: cùng một file luôn cho cùng một kết quả,
và mỗi kết luận đều dẫn được điều khoản làm căn cứ.

Một quyết định thiết kế quan trọng: **gộp các lỗi giống nhau**. Một văn bản đặt
sai phông mặc định sẽ có cả trăm đoạn cùng sai. Báo ra cả trăm dòng thì người
dùng đóng luôn không đọc. Ở đây các lỗi cùng loại, cùng giá trị sai được gộp
thành một mục kèm số lượng và vài vị trí đầu tiên.
"""

from __future__ import annotations

from collections import defaultdict

from ..docs.components import (
    CAN_CU,
    KHONG_XAC_DINH,
    NOI_DUNG,
    ThanhPhanNhanDien,
)
from ..docs.docx_reader import DoanVan, TaiLieu
from ..models import Loi, MucDo, Nhom, ViTri
from ..rules.loader import BoQuyTac

# Dưới ngưỡng này thì không dùng kết quả nhận diện để báo lỗi cỡ chữ,
# vì báo nhầm còn tệ hơn bỏ sót.
NGUONG_TIN_CAY = 0.6

# Số lỗi cùng loại tối đa hiển thị riêng lẻ trước khi gộp lại
NGUONG_GOP = 3

MUC_DO_TU_CHUOI = {
    "nghiêm trọng": MucDo.NGHIEM_TRONG,
    "cần sửa": MucDo.CAN_SUA,
    "nhắc nhở": MucDo.NHAC_NHO,
}


def _cat_ngan(chuoi: str, do_dai: int = 90) -> str:
    chuoi = " ".join(chuoi.split())
    return chuoi if len(chuoi) <= do_dai else chuoi[: do_dai - 1] + "…"


def _trong_khoang(gia_tri: float, khoang: list) -> bool:
    return khoang[0] <= gia_tri <= khoang[1]


class KiemTraTheThuc:
    def __init__(
        self,
        tai_lieu: TaiLieu,
        thanh_phan: dict[int, ThanhPhanNhanDien],
        quy_tac: BoQuyTac,
    ):
        self.tai_lieu = tai_lieu
        self.thanh_phan = thanh_phan
        self.qt = quy_tac
        self.cac_loi: list[Loi] = []
        self.nguon_quy_dinh = quy_tac.ten_quy_dinh

    # ------------------------------------------------------------------
    def chay(self) -> list[Loi]:
        self._kiem_tra_kho_giay()
        self._kiem_tra_le_trang()
        self._kiem_tra_phong_chu()
        self._kiem_tra_co_chu_va_kieu_chu()
        self._kiem_tra_doan_van_noi_dung()
        self._kiem_tra_so_trang()
        return self.cac_loi

    def _them(self, **kwargs) -> None:
        kwargs.setdefault("nhom", Nhom.A_THE_THUC)
        self.cac_loi.append(Loi(**kwargs))

    # ------------------------------------------------------------------
    # 1. Khổ giấy
    # ------------------------------------------------------------------
    def _kiem_tra_kho_giay(self) -> None:
        cf = self.qt.trang_giay
        trang = self.tai_lieu.trang
        if trang.rong_mm is None or trang.cao_mm is None:
            return

        dung_sai = cf.get("dung_sai_kho_giay_mm", 2)
        rong_chuan = cf.get("rong_mm", 210)
        cao_chuan = cf.get("cao_mm", 297)

        # Khi giấy quay ngang thì đổi chiều rồi mới so
        rong, cao = trang.rong_mm, trang.cao_mm
        if trang.huong == "ngang":
            rong, cao = cao, rong

        dung_kho = (
            abs(rong - rong_chuan) <= dung_sai
            and abs(cao - cao_chuan) <= dung_sai
        )
        if dung_kho:
            return

        self._them(
            ma="A.kho_giay",
            muc_do=MucDo.NGHIEM_TRONG,
            tieu_de="Khổ giấy không phải A4",
            mo_ta=(
                f"Văn bản đang đặt khổ {trang.rong_mm}×{trang.cao_mm} mm. "
                f"Văn bản hành chính bắt buộc dùng khổ A4 "
                f"({rong_chuan}×{cao_chuan} mm)."
            ),
            goi_y="Trong Word: Layout → Size → A4.",
            can_cu_quy_dinh=f"{self.nguon_quy_dinh}, Phụ lục I, mục II.1",
            gia_tri_hien_tai=f"{trang.rong_mm}×{trang.cao_mm} mm",
            gia_tri_yeu_cau=f"{rong_chuan}×{cao_chuan} mm (A4)",
        )

    # ------------------------------------------------------------------
    # 2. Lề trang
    # ------------------------------------------------------------------
    def _kiem_tra_le_trang(self) -> None:
        cf_le = self.qt.trang_giay.get("le", {})
        trang = self.tai_lieu.trang

        cac_le = [
            ("trên", trang.le_tren_mm, cf_le.get("tren_mm")),
            ("dưới", trang.le_duoi_mm, cf_le.get("duoi_mm")),
            ("trái", trang.le_trai_mm, cf_le.get("trai_mm")),
            ("phải", trang.le_phai_mm, cf_le.get("phai_mm")),
        ]

        for ten_le, gia_tri, khoang in cac_le:
            if gia_tri is None or not khoang:
                continue
            if _trong_khoang(gia_tri, khoang):
                continue

            huong = "hẹp hơn" if gia_tri < khoang[0] else "rộng hơn"
            self._them(
                ma=f"A.le_{ten_le}",
                muc_do=MucDo.CAN_SUA,
                tieu_de=f"Lề {ten_le} không đúng quy định",
                mo_ta=(
                    f"Lề {ten_le} đang là {gia_tri} mm, {huong} mức cho phép. "
                    f"Quy định là từ {khoang[0]} đến {khoang[1]} mm."
                ),
                goi_y=(
                    f"Trong Word: Layout → Margins → Custom Margins, "
                    f"đặt lề {ten_le} trong khoảng {khoang[0]}–{khoang[1]} mm."
                ),
                can_cu_quy_dinh=f"{self.nguon_quy_dinh}, Phụ lục I, mục II.2",
                gia_tri_hien_tai=f"{gia_tri} mm",
                gia_tri_yeu_cau=f"{khoang[0]}–{khoang[1]} mm",
            )

    # ------------------------------------------------------------------
    # 3. Phông chữ — gộp theo tên phông sai
    # ------------------------------------------------------------------
    def _kiem_tra_phong_chu(self) -> None:
        cf = self.qt.phong_chu
        ten_chuan = cf.get("ten_chuan", "Times New Roman")
        tuong_duong = {t.lower() for t in cf.get("ten_tuong_duong", [ten_chuan])}

        vi_pham: dict[str, list[DoanVan]] = defaultdict(list)

        for doan in self.tai_lieu.cac_doan:
            if doan.la_dong_trong:
                continue
            phong = doan.chu.phong
            if phong is None:
                continue
            if phong.lower() in tuong_duong:
                continue
            vi_pham[phong].append(doan)

        for phong_sai, cac_doan in sorted(
            vi_pham.items(), key=lambda kv: -len(kv[1])
        ):
            so_luong = len(cac_doan)
            dau_tien = cac_doan[0]

            if so_luong <= NGUONG_GOP:
                mo_ta = (
                    f"Đoạn văn đang dùng phông “{phong_sai}”. "
                    f"Văn bản hành chính bắt buộc dùng phông {ten_chuan}."
                )
            else:
                cac_vi_tri = ", ".join(str(d.chi_so + 1) for d in cac_doan[:5])
                mo_ta = (
                    f"Có {so_luong} đoạn đang dùng phông “{phong_sai}” "
                    f"thay vì {ten_chuan} — đoạn số {cac_vi_tri}"
                    f"{' và các đoạn khác' if so_luong > 5 else ''}."
                )

            self._them(
                ma="A.phong_chu",
                muc_do=MucDo.NGHIEM_TRONG,
                tieu_de=f"Sai phông chữ: {phong_sai}",
                mo_ta=mo_ta,
                goi_y=(
                    f"Chọn toàn bộ văn bản (Ctrl+A) rồi đổi phông về {ten_chuan}. "
                    "Lưu ý kiểm tra lại phần đầu trang, chân trang và bảng biểu "
                    "vì chọn toàn bộ không áp được vào các vùng đó."
                ),
                can_cu_quy_dinh=f"{self.nguon_quy_dinh}, Phụ lục I, mục II.3",
                vi_tri=ViTri(
                    chi_so_doan=dau_tien.chi_so,
                    trich_doan=_cat_ngan(dau_tien.van_ban),
                ),
                gia_tri_hien_tai=phong_sai,
                gia_tri_yeu_cau=ten_chuan,
            )

    # ------------------------------------------------------------------
    # 4. Cỡ chữ và kiểu chữ theo từng thành phần thể thức
    # ------------------------------------------------------------------
    def _kiem_tra_co_chu_va_kieu_chu(self) -> None:
        # Gom theo (mã thành phần, loại vi phạm, giá trị sai) để gộp
        gom: dict[tuple, list[tuple[DoanVan, dict]]] = defaultdict(list)

        for chi_so, nhan_dien in self.thanh_phan.items():
            if nhan_dien.ma_thanh_phan in (KHONG_XAC_DINH, CAN_CU):
                continue
            if nhan_dien.do_tin_cay < NGUONG_TIN_CAY:
                continue

            quy_tac = self.qt.quy_tac_thanh_phan(nhan_dien.ma_thanh_phan)
            if not quy_tac:
                continue

            doan = self.tai_lieu.cac_doan[chi_so]
            if doan.la_dong_trong:
                continue

            ten_hien_thi = quy_tac.get("ten_hien_thi", nhan_dien.ma_thanh_phan)
            muc_do = MUC_DO_TU_CHUOI.get(
                quy_tac.get("muc_do_khi_sai", "cần sửa"), MucDo.CAN_SUA
            )
            can_xac_nhan = nhan_dien.do_tin_cay < 0.9

            # --- Cỡ chữ ---
            khoang_co = quy_tac.get("co_chu")
            co_hien_tai = doan.chu.co_chu_pt
            if khoang_co and co_hien_tai is not None:
                if not _trong_khoang(co_hien_tai, khoang_co):
                    khoa = (
                        nhan_dien.ma_thanh_phan,
                        "co_chu",
                        co_hien_tai,
                    )
                    gom[khoa].append(
                        (
                            doan,
                            {
                                "ten_hien_thi": ten_hien_thi,
                                "muc_do": muc_do,
                                "khoang": khoang_co,
                                "can_xac_nhan": can_xac_nhan,
                            },
                        )
                    )

            # --- Kiểu chữ: đậm, nghiêng, in hoa ---
            self._kiem_kieu_chu(
                doan, quy_tac, ten_hien_thi, muc_do, can_xac_nhan
            )

        self._xuat_loi_co_chu(gom)

    def _xuat_loi_co_chu(self, gom: dict) -> None:
        for (ma_tp, _, co_sai), danh_sach in gom.items():
            doan_dau, ctx = danh_sach[0]
            khoang = ctx["khoang"]
            ten_hien_thi = ctx["ten_hien_thi"]
            so_luong = len(danh_sach)

            yeu_cau = (
                f"{khoang[0]}"
                if khoang[0] == khoang[1]
                else f"{khoang[0]}–{khoang[1]}"
            )
            co_sai_hien_thi = (
                f"{co_sai:g}" if co_sai == int(co_sai) else f"{co_sai}"
            )

            phan_so_luong = (
                "" if so_luong == 1 else f" ({so_luong} chỗ cùng lỗi này)"
            )

            self._them(
                ma=f"A.co_chu.{ma_tp}",
                muc_do=ctx["muc_do"],
                tieu_de=f"Cỡ chữ {ten_hien_thi} không đúng",
                mo_ta=(
                    f"{ten_hien_thi} đang để cỡ {co_sai_hien_thi}, "
                    f"quy định là cỡ {yeu_cau}{phan_so_luong}."
                ),
                goi_y=f"Đặt lại cỡ chữ {yeu_cau} cho {ten_hien_thi.lower()}.",
                can_cu_quy_dinh=(
                    f"{self.nguon_quy_dinh}, Phụ lục I, bảng thể thức "
                    f"và kỹ thuật trình bày"
                ),
                vi_tri=ViTri(
                    chi_so_doan=doan_dau.chi_so,
                    trich_doan=_cat_ngan(doan_dau.van_ban),
                    ten_thanh_phan=ten_hien_thi,
                ),
                gia_tri_hien_tai=f"cỡ {co_sai_hien_thi}",
                gia_tri_yeu_cau=f"cỡ {yeu_cau}",
                can_nguoi_xac_nhan=ctx["can_xac_nhan"],
            )

    def _kiem_kieu_chu(
        self,
        doan: DoanVan,
        quy_tac: dict,
        ten_hien_thi: str,
        muc_do: MucDo,
        can_xac_nhan: bool,
    ) -> None:
        # Một số thành phần chỉ áp quy tắc kiểu chữ khi đoạn đủ dài, để không
        # báo nhầm lên các tiêu đề mục nhỏ nằm trong thân văn bản.
        do_dai_toi_thieu = quy_tac.get("chi_kiem_kieu_chu_khi_dai_hon")
        if do_dai_toi_thieu and len(doan.van_ban.strip()) < do_dai_toi_thieu:
            return

        vi_tri = ViTri(
            chi_so_doan=doan.chi_so,
            trich_doan=_cat_ngan(doan.van_ban),
            ten_thanh_phan=ten_hien_thi,
        )
        can_cu = (
            f"{self.nguon_quy_dinh}, Phụ lục I, bảng thể thức "
            f"và kỹ thuật trình bày"
        )

        # In đậm
        yeu_cau_dam = quy_tac.get("in_dam")
        if yeu_cau_dam is not None and doan.chu.in_dam != yeu_cau_dam:
            self._them(
                ma="A.in_dam",
                muc_do=muc_do,
                tieu_de=(
                    f"{ten_hien_thi} phải in đậm"
                    if yeu_cau_dam
                    else f"{ten_hien_thi} không được in đậm"
                ),
                mo_ta=(
                    f"{ten_hien_thi} hiện "
                    f"{'không được in đậm' if yeu_cau_dam else 'đang in đậm'}, "
                    f"trái với quy định."
                ),
                goi_y=(
                    f"{'Bật' if yeu_cau_dam else 'Tắt'} chế độ in đậm "
                    f"cho {ten_hien_thi.lower()}."
                ),
                can_cu_quy_dinh=can_cu,
                vi_tri=vi_tri,
                can_nguoi_xac_nhan=can_xac_nhan,
            )

        # In nghiêng
        yeu_cau_nghieng = quy_tac.get("in_nghieng")
        if (
            yeu_cau_nghieng is not None
            and doan.chu.in_nghieng != yeu_cau_nghieng
        ):
            self._them(
                ma="A.in_nghieng",
                muc_do=muc_do,
                tieu_de=(
                    f"{ten_hien_thi} phải in nghiêng"
                    if yeu_cau_nghieng
                    else f"{ten_hien_thi} không được in nghiêng"
                ),
                mo_ta=(
                    f"{ten_hien_thi} hiện "
                    f"{'không nghiêng' if yeu_cau_nghieng else 'đang in nghiêng'}, "
                    f"trái với quy định."
                ),
                goi_y=(
                    f"{'Bật' if yeu_cau_nghieng else 'Tắt'} chế độ in nghiêng "
                    f"cho {ten_hien_thi.lower()}."
                ),
                can_cu_quy_dinh=can_cu,
                vi_tri=vi_tri,
                can_nguoi_xac_nhan=can_xac_nhan,
            )

        # Viết hoa toàn bộ
        if quy_tac.get("in_hoa") is True:
            chu_thuc_te = doan.van_ban.strip()
            # w:caps làm chữ hiển thị hoa dù gõ thường — vẫn tính là đạt
            if not doan.chu.in_hoa_bang_dinh_dang and chu_thuc_te != chu_thuc_te.upper():
                self._them(
                    ma="A.in_hoa",
                    muc_do=muc_do,
                    tieu_de=f"{ten_hien_thi} phải viết hoa toàn bộ",
                    mo_ta=(
                        f"{ten_hien_thi} đang không viết hoa toàn bộ. "
                        f"Quy định yêu cầu viết hoa toàn bộ thành phần này."
                    ),
                    goi_y=f"Viết hoa toàn bộ chữ trong {ten_hien_thi.lower()}.",
                    can_cu_quy_dinh=can_cu,
                    vi_tri=vi_tri,
                    can_nguoi_xac_nhan=can_xac_nhan,
                )

    # ------------------------------------------------------------------
    # 5. Giãn dòng, cách đoạn, thụt đầu dòng của phần nội dung
    # ------------------------------------------------------------------
    def _kiem_tra_doan_van_noi_dung(self) -> None:
        cf = self.qt.doan_van_noi_dung
        gian = cf.get("gian_dong", {})
        cach = cf.get("cach_doan_pt", {})
        thut_cho_phep = cf.get("thut_dau_dong_cm", [])
        dung_sai = cf.get("dung_sai_cm", 0.05)

        loi_gian_dong: list[DoanVan] = []
        loi_gian_dong_gia_tri: list[float] = []
        loi_thut: list[DoanVan] = []

        for chi_so, nhan_dien in self.thanh_phan.items():
            if nhan_dien.ma_thanh_phan not in (NOI_DUNG, CAN_CU):
                continue
            doan = self.tai_lieu.cac_doan[chi_so]
            if doan.la_dong_trong or doan.trong_bang:
                continue

            # --- Giãn dòng ---
            if doan.gian_dong is not None and gian:
                toi_thieu = gian.get("toi_thieu", 1.0)
                toi_da = gian.get("toi_da", 1.5)
                if not (toi_thieu - 0.01 <= doan.gian_dong <= toi_da + 0.01):
                    loi_gian_dong.append(doan)
                    loi_gian_dong_gia_tri.append(doan.gian_dong)

            # --- Thụt đầu dòng ---
            # Chỉ xét đoạn đủ dài, vì dòng ngắn thường là tiêu đề mục
            if thut_cho_phep and len(doan.van_ban.strip()) > 80:
                thut = doan.thut_dau_dong_cm
                if thut is not None and thut > 0:
                    hop_le = any(
                        abs(thut - m) <= dung_sai for m in thut_cho_phep
                    )
                    if not hop_le:
                        loi_thut.append(doan)

        self._bao_loi_gian_dong(loi_gian_dong, loi_gian_dong_gia_tri, gian)
        self._bao_loi_thut_dau_dong(loi_thut, thut_cho_phep)
        self._bao_loi_cach_doan(cach)

    def _bao_loi_gian_dong(
        self, cac_doan: list[DoanVan], gia_tri: list[float], gian: dict
    ) -> None:
        if not cac_doan:
            return
        toi_thieu = gian.get("toi_thieu", 1.0)
        toi_da = gian.get("toi_da", 1.5)
        dau = cac_doan[0]
        tb = sum(gia_tri) / len(gia_tri)

        self._them(
            ma="A.gian_dong",
            muc_do=MucDo.CAN_SUA,
            tieu_de="Giãn dòng ngoài khoảng cho phép",
            mo_ta=(
                f"Có {len(cac_doan)} đoạn nội dung đặt giãn dòng khoảng "
                f"{tb:.2f} dòng. Quy định là tối thiểu {toi_thieu:g} "
                f"(dòng đơn) và tối đa {toi_da:g} dòng."
            ),
            goi_y=(
                "Chọn phần nội dung → Paragraph → Line spacing, "
                f"đặt trong khoảng {toi_thieu:g}–{toi_da:g}."
            ),
            can_cu_quy_dinh=f"{self.nguon_quy_dinh}, Phụ lục I, mục IV.6",
            vi_tri=ViTri(
                chi_so_doan=dau.chi_so, trich_doan=_cat_ngan(dau.van_ban)
            ),
            gia_tri_hien_tai=f"{tb:.2f} dòng",
            gia_tri_yeu_cau=f"{toi_thieu:g}–{toi_da:g} dòng",
        )

    def _bao_loi_thut_dau_dong(
        self, cac_doan: list[DoanVan], cho_phep: list
    ) -> None:
        if not cac_doan or not cho_phep:
            return
        dau = cac_doan[0]
        thut = dau.thut_dau_dong_cm or 0
        cac_muc = " hoặc ".join(f"{m:g} cm" for m in cho_phep)

        self._them(
            ma="A.thut_dau_dong",
            muc_do=MucDo.NHAC_NHO,
            tieu_de="Thụt đầu dòng không đúng mức quy định",
            mo_ta=(
                f"Có {len(cac_doan)} đoạn thụt đầu dòng {thut:.2f} cm. "
                f"Quy định là {cac_muc}."
            ),
            goi_y=f"Đặt lại thụt đầu dòng {cac_muc} cho các đoạn nội dung.",
            can_cu_quy_dinh=f"{self.nguon_quy_dinh}, Phụ lục I, mục IV.6",
            vi_tri=ViTri(
                chi_so_doan=dau.chi_so, trich_doan=_cat_ngan(dau.van_ban)
            ),
            gia_tri_hien_tai=f"{thut:.2f} cm",
            gia_tri_yeu_cau=cac_muc,
        )

    def _bao_loi_cach_doan(self, cach: dict) -> None:
        if not cach:
            return
        toi_thieu = cach.get("toi_thieu", 6)

        cac_doan_thieu: list[DoanVan] = []
        for chi_so, nhan_dien in self.thanh_phan.items():
            if nhan_dien.ma_thanh_phan != NOI_DUNG:
                continue
            doan = self.tai_lieu.cac_doan[chi_so]
            if doan.la_dong_trong or doan.trong_bang:
                continue
            tong_cach = doan.cach_truoc_pt + doan.cach_sau_pt
            if tong_cach < toi_thieu:
                cac_doan_thieu.append(doan)

        # Nhiều văn bản ngăn đoạn bằng dòng trống thay vì đặt khoảng cách đoạn.
        # Cách đó vẫn đọc được nên chỉ nhắc khi hầu hết các đoạn đều thiếu.
        tong_noi_dung = sum(
            1
            for nd in self.thanh_phan.values()
            if nd.ma_thanh_phan == NOI_DUNG
        )
        if not cac_doan_thieu or tong_noi_dung == 0:
            return
        if len(cac_doan_thieu) / tong_noi_dung < 0.8:
            return

        co_dong_trong = any(d.la_dong_trong for d in self.tai_lieu.cac_doan)
        if co_dong_trong:
            return  # đang ngăn đoạn bằng dòng trống, chấp nhận được

        dau = cac_doan_thieu[0]
        self._them(
            ma="A.cach_doan",
            muc_do=MucDo.NHAC_NHO,
            tieu_de="Khoảng cách giữa các đoạn nhỏ hơn quy định",
            mo_ta=(
                f"Các đoạn nội dung đang đặt khoảng cách dưới {toi_thieu} pt "
                f"và cũng không ngăn cách bằng dòng trống."
            ),
            goi_y=(
                f"Chọn phần nội dung → Paragraph → Spacing, "
                f"đặt Before hoặc After tối thiểu {toi_thieu} pt."
            ),
            can_cu_quy_dinh=f"{self.nguon_quy_dinh}, Phụ lục I, mục IV.6",
            vi_tri=ViTri(
                chi_so_doan=dau.chi_so, trich_doan=_cat_ngan(dau.van_ban)
            ),
            gia_tri_yeu_cau=f"tối thiểu {toi_thieu} pt",
        )

    # ------------------------------------------------------------------
    # 6. Đánh số trang
    # ------------------------------------------------------------------
    def _kiem_tra_so_trang(self) -> None:
        tl = self.tai_lieu
        quy_tac = self.qt.quy_tac_thanh_phan("so_trang") or {}
        can_cu = f"{self.nguon_quy_dinh}, Phụ lục I, mục II.4"

        # Văn bản ngắn một trang thì không bắt buộc đánh số
        if len(tl.cac_doan) < 40 and not tl.co_danh_so_trang:
            return

        if not tl.co_danh_so_trang:
            self._them(
                ma="A.so_trang_thieu",
                muc_do=MucDo.CAN_SUA,
                tieu_de="Văn bản chưa đánh số trang",
                mo_ta=(
                    "Không tìm thấy trường số trang trong phần đầu trang "
                    "hoặc chân trang."
                ),
                goi_y=(
                    "Chèn số trang ở phần đầu trang, canh giữa, "
                    "và bật tùy chọn khác biệt cho trang đầu để ẩn số trang 1."
                ),
                can_cu_quy_dinh=can_cu,
            )
            return

        if not tl.so_trang_can_giua:
            self._them(
                ma="A.so_trang_can_le",
                muc_do=MucDo.CAN_SUA,
                tieu_de="Số trang không canh giữa",
                mo_ta="Số trang phải được canh giữa theo chiều ngang của trang.",
                goi_y="Đặt căn lề giữa cho đoạn chứa số trang.",
                can_cu_quy_dinh=can_cu,
            )

        if not tl.so_trang_o_dau_trang:
            self._them(
                ma="A.so_trang_vi_tri",
                muc_do=MucDo.NHAC_NHO,
                tieu_de="Số trang không đặt ở phần lề trên",
                mo_ta=(
                    "Số trang đang đặt ở chân trang. Quy định là đặt ở "
                    "phần lề trên của văn bản."
                ),
                goi_y="Chuyển số trang lên phần đầu trang.",
                can_cu_quy_dinh=can_cu,
            )

        if not tl.trang.an_so_trang_dau:
            self._them(
                ma="A.so_trang_dau",
                muc_do=MucDo.CAN_SUA,
                tieu_de="Trang đầu vẫn hiển thị số trang",
                mo_ta=(
                    "Quy định yêu cầu không hiển thị số trang ở trang thứ nhất, "
                    "nhưng văn bản chưa bật tùy chọn khác biệt cho trang đầu."
                ),
                goi_y=(
                    "Trong Word: nhấp đúp vào phần đầu trang → "
                    "tích Different First Page."
                ),
                can_cu_quy_dinh=can_cu,
            )


def kiem_tra_the_thuc(
    tai_lieu: TaiLieu,
    thanh_phan: dict[int, ThanhPhanNhanDien],
    quy_tac: BoQuyTac,
) -> list[Loi]:
    return KiemTraTheThuc(tai_lieu, thanh_phan, quy_tac).chay()
