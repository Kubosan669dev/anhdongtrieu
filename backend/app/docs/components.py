"""
Nhận diện các thành phần thể thức trong một văn bản hành chính.

Đây là bước bắt buộc trước khi kiểm tra cỡ chữ, vì Nghị định 30 quy định cỡ chữ
KHÁC NHAU cho từng thành phần: Quốc hiệu 12-13, tên loại văn bản 13-14,
"Nơi nhận:" cỡ 12, các dòng nơi nhận cỡ 11. Không biết đoạn nào là thành phần gì
thì không thể kết luận cỡ chữ đúng hay sai.

Toàn bộ nhận diện dựa trên dấu hiệu văn bản và vị trí, chạy bằng mã lập trình.
Văn bản hành chính Việt Nam có cấu trúc rất chuẩn hóa nên cách này đủ chính xác.
Đoạn nào không nhận ra được thì để là "không xác định" và bỏ qua khi kiểm tra
cỡ chữ, chứ không đoán bừa rồi báo lỗi sai.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .docx_reader import DoanVan, TaiLieu

# Mã thành phần — trùng với khóa trong file nd30.yaml
QUOC_HIEU = "quoc_hieu"
TIEU_NGU = "tieu_ngu"
CO_QUAN_CHU_QUAN = "ten_co_quan_chu_quan"
CO_QUAN_BAN_HANH = "ten_co_quan_ban_hanh"
SO_KY_HIEU = "so_ky_hieu"
DIA_DANH_NGAY_THANG = "dia_danh_ngay_thang"
TEN_LOAI = "ten_loai_van_ban"
TRICH_YEU = "trich_yeu"
TRICH_YEU_CONG_VAN = "trich_yeu_cong_van"
CAN_CU = "can_cu"
NOI_DUNG = "noi_dung"
NOI_NHAN_TIEU_DE = "noi_nhan_tieu_de"
NOI_NHAN_DANH_SACH = "noi_nhan_danh_sach"
CHUC_VU_NGUOI_KY = "chuc_vu_nguoi_ky"
HO_TEN_NGUOI_KY = "ho_ten_nguoi_ky"
DAU_DO_MAT = "dau_do_mat"
KHONG_XAC_DINH = "khong_xac_dinh"

# Dấu chỉ độ mật đứng riêng một dòng. Phải nhận ra để không áp quy tắc
# đoạn văn nội dung lên nó — nếu không, dòng "MẬT" in đậm sẽ bị báo là
# "nội dung văn bản không được in đậm".
MAU_DAU_DO_MAT = re.compile(
    r"^\s*(TUYỆT MẬT|TỐI MẬT|MẬT)\s*$", re.IGNORECASE
)


def bo_dau(chuoi: str) -> str:
    """Bỏ dấu tiếng Việt để so khớp không phụ thuộc cách gõ dấu."""
    chuoi = chuoi.replace("đ", "d").replace("Đ", "D")
    tach = unicodedata.normalize("NFD", chuoi)
    return "".join(c for c in tach if unicodedata.category(c) != "Mn")


def chuan_hoa(chuoi: str) -> str:
    """Gom khoảng trắng, bỏ dấu, viết hoa — dùng để so khớp mẫu cố định."""
    return re.sub(r"\s+", " ", bo_dau(chuoi)).strip().upper()


# Tên các loại văn bản hành chính, dùng để nhận diện dòng tên loại
TEN_CAC_LOAI_VAN_BAN = [
    "TO TRINH",
    "QUYET DINH",
    "BAO CAO",
    "KE HOACH",
    "THONG BAO",
    "BIEN BAN",
    "GIAY MOI",
    "GIAY UY QUYEN",
    "GIAY GIOI THIEU",
    "PHUONG AN",
    "DE AN",
    "NGHI QUYET",
    "CHI THI",
    "QUY CHE",
    "QUY DINH",
    "HUONG DAN",
    "CONG VAN",
    "DON DE NGHI",
    "TO KHAI",
    "PHIEU",
    "HOP DONG",
]

# Từ mở đầu dòng chức vụ người ký
DAU_HIEU_CHUC_VU = [
    "TM.",
    "KT.",
    "TL.",
    "TUQ.",
    "THUA LENH",
    "THUA UY QUYEN",
    "CHU TICH",
    "PHO CHU TICH",
    "GIAM DOC",
    "PHO GIAM DOC",
    "TRUONG PHONG",
    "PHO TRUONG PHONG",
    "THU TRUONG",
    "HIEU TRUONG",
]

MAU_SO_KY_HIEU = re.compile(r"^\s*S[ốô]\s*:?\s*(?P<ky_hieu>\S+)", re.IGNORECASE)
MAU_DIA_DANH_NGAY = re.compile(
    r"^(?P<dia_danh>[^,]{2,40}),\s*ng[àa]y\s+.{1,30}(n[ăa]m\s+\d{4}|\d{4})",
    re.IGNORECASE,
)
MAU_CAN_CU = re.compile(r"^\s*C[ăa]n\s+c[ứu]\s", re.IGNORECASE)
MAU_NOI_NHAN = re.compile(r"^\s*N[ơo]i\s+nh[ậa]n\s*:", re.IGNORECASE)
MAU_TRICH_YEU_CONG_VAN = re.compile(r"^\s*\(?\s*V/v\b", re.IGNORECASE)
MAU_DONG_NOI_NHAN = re.compile(r"^\s*[-–—•+*]\s*\S")
MAU_LUU_VT = re.compile(r"^\s*[-–—]?\s*L[ưu]u\s*:", re.IGNORECASE)


@dataclass
class ThanhPhanNhanDien:
    """Kết quả nhận diện cho một đoạn văn."""

    chi_so_doan: int
    ma_thanh_phan: str
    do_tin_cay: float  # 0..1 — dưới 0,6 thì không dùng để báo lỗi cỡ chữ


class BoNhanDienThanhPhan:
    def __init__(self, tai_lieu: TaiLieu):
        self.tai_lieu = tai_lieu
        self.cac_doan = tai_lieu.cac_doan
        self.ket_qua: dict[int, ThanhPhanNhanDien] = {}

    # ------------------------------------------------------------------
    def nhan_dien(self) -> dict[int, ThanhPhanNhanDien]:
        self._nhan_dien_phan_dau()
        self._nhan_dien_phan_cuoi()
        self._nhan_dien_phan_giua()
        return self.ket_qua

    def _ghi(
        self,
        chi_so: int,
        ma: str,
        do_tin_cay: float = 1.0,
        ghi_de: bool = False,
    ) -> None:
        """
        Ghi kết quả nhận diện cho một đoạn.

        Mặc định không ghi đè kết quả đã có độ tin cậy bằng hoặc cao hơn.
        Cờ `ghi_de` dành cho các trường hợp có bằng chứng mới chắc chắn hơn —
        ví dụ khi tìm thấy cơ quan thứ hai thì cơ quan phía trên chuyển thành
        cơ quan chủ quản, hoặc khi phần cuối văn bản xác định lại một dòng
        đã bị phần đầu nhận nhầm.
        """
        cu = self.ket_qua.get(chi_so)
        if cu is not None and not ghi_de and cu.do_tin_cay >= do_tin_cay:
            return
        self.ket_qua[chi_so] = ThanhPhanNhanDien(chi_so, ma, do_tin_cay)

    # ------------------------------------------------------------------
    # Phần đầu văn bản: Quốc hiệu, tiêu ngữ, cơ quan, số ký hiệu, ngày tháng,
    # tên loại, trích yếu. Chỉ quét trong 25 đoạn đầu.
    # ------------------------------------------------------------------
    def _nhan_dien_phan_dau(self) -> None:
        gioi_han = min(25, len(self.cac_doan))
        chi_so_ten_loai: int | None = None

        for i in range(gioi_han):
            doan = self.cac_doan[i]
            if doan.la_dong_trong:
                continue

            noi_dung = doan.van_ban.strip()
            chuan = chuan_hoa(noi_dung)

            # Quốc hiệu — chấp nhận cả "CỘNG HOÀ" lẫn "CỘNG HÒA"
            if "CONG HOA XA HOI CHU NGHIA VIET NAM" in chuan:
                self._ghi(i, QUOC_HIEU, 1.0)
                continue

            # Tiêu ngữ
            if "DOC LAP" in chuan and "TU DO" in chuan and "HANH PHUC" in chuan:
                self._ghi(i, TIEU_NGU, 1.0)
                continue

            # Số, ký hiệu văn bản
            if MAU_SO_KY_HIEU.match(noi_dung) and len(noi_dung) < 60:
                self._ghi(i, SO_KY_HIEU, 1.0)
                continue

            # Địa danh và ngày tháng
            if MAU_DIA_DANH_NGAY.match(noi_dung) and len(noi_dung) < 80:
                self._ghi(i, DIA_DANH_NGAY_THANG, 0.95)
                continue

            # Trích yếu công văn
            if MAU_TRICH_YEU_CONG_VAN.match(noi_dung):
                self._ghi(i, TRICH_YEU_CONG_VAN, 0.9)
                continue

            # Tên loại văn bản — xét trước tên cơ quan, vì sau khi đã gặp
            # tên loại thì không còn thành phần cơ quan nào nữa
            if chi_so_ten_loai is None and self._la_ten_loai(noi_dung, chuan):
                self._ghi(i, TEN_LOAI, 1.0)
                chi_so_ten_loai = i
                continue

            # Tên cơ quan ban hành / chủ quản.
            # Chỉ nhận diện ở phần trên tên loại văn bản, nếu không thì dòng
            # "TM. ỦY BAN NHÂN DÂN" ở cuối văn bản sẽ bị nhận nhầm.
            if chi_so_ten_loai is None and self._la_ten_co_quan(noi_dung, chuan):
                # Nếu đã có một cơ quan phía trên thì cái trên là chủ quản
                da_co = [
                    c
                    for c in self.ket_qua.values()
                    if c.ma_thanh_phan
                    in (CO_QUAN_BAN_HANH, CO_QUAN_CHU_QUAN)
                ]
                if da_co:
                    truoc = min(da_co, key=lambda c: c.chi_so_doan)
                    self._ghi(
                        truoc.chi_so_doan, CO_QUAN_CHU_QUAN, 0.85, ghi_de=True
                    )
                self._ghi(i, CO_QUAN_BAN_HANH, 0.9)
                continue

        # Trích yếu là đoạn có chữ đầu tiên ngay sau tên loại văn bản
        if chi_so_ten_loai is not None:
            for j in range(chi_so_ten_loai + 1, min(chi_so_ten_loai + 5, len(self.cac_doan))):
                doan = self.cac_doan[j]
                if doan.la_dong_trong:
                    continue
                if j in self.ket_qua:
                    break
                noi_dung = doan.van_ban.strip()
                # Trích yếu là câu ngắn, không phải câu căn cứ
                if MAU_CAN_CU.match(noi_dung) or len(noi_dung) > 300:
                    break
                self._ghi(j, TRICH_YEU, 0.85)
                break

    def _la_ten_co_quan(self, noi_dung: str, chuan: str) -> bool:
        if len(noi_dung) > 90:
            return False
        # "TM. ỦY BAN NHÂN DÂN" là thể thức đề ký, không phải tên cơ quan
        if any(chuan.startswith(d) for d in DAU_HIEU_CHUC_VU):
            return False
        tu_khoa = (
            "UY BAN NHAN DAN",
            "HOI DONG NHAN DAN",
            "UBND",
            "HDND",
            "SO ",
            "PHONG ",
            "BAN ",
            "VAN PHONG",
        )
        if not any(t in chuan for t in tu_khoa):
            return False
        # Tên cơ quan viết in hoa toàn bộ
        return noi_dung == noi_dung.upper()

    def _la_ten_loai(self, noi_dung: str, chuan: str) -> bool:
        if len(noi_dung) > 90:
            return False
        if noi_dung != noi_dung.upper():
            return False
        return any(chuan.startswith(loai) for loai in TEN_CAC_LOAI_VAN_BAN)

    # ------------------------------------------------------------------
    # Phần cuối văn bản: nơi nhận, chức vụ và họ tên người ký.
    # Quét ngược từ cuối lên, trong 30 đoạn cuối.
    # ------------------------------------------------------------------
    def _nhan_dien_phan_cuoi(self) -> None:
        tong = len(self.cac_doan)
        bat_dau = max(0, tong - 30)
        chi_so_noi_nhan: int | None = None

        for i in range(bat_dau, tong):
            doan = self.cac_doan[i]
            if doan.la_dong_trong:
                continue
            noi_dung = doan.van_ban.strip()

            if MAU_NOI_NHAN.match(noi_dung):
                self._ghi(i, NOI_NHAN_TIEU_DE, 1.0)
                chi_so_noi_nhan = i
                continue

            chuan = chuan_hoa(noi_dung)
            if self._la_chuc_vu_nguoi_ky(noi_dung, chuan):
                self._ghi(i, CHUC_VU_NGUOI_KY, 0.9)

        # Các dòng liệt kê nơi nhận nằm ngay sau dòng "Nơi nhận:"
        if chi_so_noi_nhan is not None:
            for j in range(chi_so_noi_nhan + 1, tong):
                doan = self.cac_doan[j]
                if doan.la_dong_trong:
                    continue
                if j in self.ket_qua:
                    continue
                noi_dung = doan.van_ban.strip()
                if MAU_DONG_NOI_NHAN.match(noi_dung) or MAU_LUU_VT.match(noi_dung):
                    self._ghi(j, NOI_NHAN_DANH_SACH, 0.9)
                else:
                    # Hết khối nơi nhận
                    break

        # Họ tên người ký: đoạn có chữ đầu tiên sau chức vụ, cách vài dòng trống
        cac_chuc_vu = [
            c.chi_so_doan
            for c in self.ket_qua.values()
            if c.ma_thanh_phan == CHUC_VU_NGUOI_KY
        ]
        if cac_chuc_vu:
            sau_cung = max(cac_chuc_vu)
            for j in range(sau_cung + 1, tong):
                doan = self.cac_doan[j]
                if doan.la_dong_trong:
                    continue
                if j in self.ket_qua:
                    continue
                noi_dung = doan.van_ban.strip()
                # Họ tên là dòng ngắn, không có dấu chấm câu kết thúc
                if len(noi_dung) <= 50 and not noi_dung.endswith((".", ":", ";")):
                    self._ghi(j, HO_TEN_NGUOI_KY, 0.8)
                break

    def _la_chuc_vu_nguoi_ky(self, noi_dung: str, chuan: str) -> bool:
        if len(noi_dung) > 70:
            return False
        if noi_dung != noi_dung.upper():
            return False
        return any(chuan.startswith(d) for d in DAU_HIEU_CHUC_VU)

    # ------------------------------------------------------------------
    # Phần giữa: căn cứ và nội dung
    # ------------------------------------------------------------------
    def _nhan_dien_phan_giua(self) -> None:
        for i, doan in enumerate(self.cac_doan):
            if i in self.ket_qua or doan.la_dong_trong:
                continue

            noi_dung = doan.van_ban.strip()

            if MAU_CAN_CU.match(noi_dung):
                self._ghi(i, CAN_CU, 1.0)
                continue

            if MAU_DAU_DO_MAT.match(noi_dung):
                self._ghi(i, DAU_DO_MAT, 1.0)
                continue

            # Đoạn nằm trong bảng không áp quy tắc đoạn văn nội dung
            if doan.trong_bang:
                self._ghi(i, KHONG_XAC_DINH, 1.0)
                continue

            self._ghi(i, NOI_DUNG, 0.75)


def nhan_dien_thanh_phan(tai_lieu: TaiLieu) -> dict[int, ThanhPhanNhanDien]:
    return BoNhanDienThanhPhan(tai_lieu).nhan_dien()
