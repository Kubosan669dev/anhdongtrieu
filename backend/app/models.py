"""
Cấu trúc dữ liệu cho kết quả kiểm tra.

Nguyên tắc bắt buộc: mỗi lỗi phát hiện được đều phải kèm căn cứ quy định
(`can_cu_quy_dinh`). Người dùng là công chức, họ cần biết mình sai theo điều nào
để còn giải thích lại với cấp trên. Một cảnh báo không dẫn được căn cứ thì
không có giá trị sử dụng.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class MucDo(str, Enum):
    NGHIEM_TRONG = "nghiêm trọng"
    CAN_SUA = "cần sửa"
    NHAC_NHO = "nhắc nhở"


class Nhom(str, Enum):
    A_THE_THUC = "A"          # Thể thức và kỹ thuật trình bày
    B_CHINH_TA = "B"          # Chính tả và hành văn
    C_HIEU_LUC = "C"          # Đối soát hiệu lực căn cứ
    D_CAN_CU_THIEU = "D"      # Căn cứ còn thiếu
    E_NHAY_CAM = "E"          # Từ khóa nhạy cảm, độ mật, dữ liệu cá nhân
    F_SO_SANH = "F"           # So sánh với bản gốc


THU_TU_MUC_DO = {
    MucDo.NGHIEM_TRONG: 0,
    MucDo.CAN_SUA: 1,
    MucDo.NHAC_NHO: 2,
}


class ViTri(BaseModel):
    """Vị trí của lỗi trong văn bản, để giao diện nhảy tới đúng chỗ."""

    chi_so_doan: int | None = None
    trich_doan: str | None = Field(
        default=None, description="Đoạn chữ có vấn đề, cắt ngắn để hiển thị"
    )
    ten_thanh_phan: str | None = Field(
        default=None, description="Thành phần thể thức, ví dụ Quốc hiệu"
    )


class Loi(BaseModel):
    ma: str = Field(description="Mã lỗi, dùng để thống kê và lọc")
    nhom: Nhom
    muc_do: MucDo
    tieu_de: str
    mo_ta: str
    goi_y: str | None = Field(default=None, description="Cách sửa cụ thể")
    can_cu_quy_dinh: str = Field(
        description="Điều khoản làm căn cứ cho kết luận này"
    )
    vi_tri: ViTri = Field(default_factory=ViTri)

    gia_tri_hien_tai: str | None = None
    gia_tri_yeu_cau: str | None = None

    can_nguoi_xac_nhan: bool = Field(
        default=False,
        description=(
            "True khi kết luận không chắc chắn tuyệt đối — ví dụ nguồn là bản "
            "scan, hoặc nhận diện thành phần thể thức có độ tin cậy thấp"
        ),
    )

    tu_sua_duoc: bool = Field(
        default=False,
        description=(
            "True khi lỗi này có đáp án duy nhất và không đụng tới ý nghĩa "
            "văn bản, nên chức năng tải file đã sửa xử lý được. "
            "False với các lỗi cần người quyết định."
        ),
    )


class ThongTinVanBan(BaseModel):
    """Thông tin nhận diện được về văn bản, hiển thị ở đầu báo cáo."""

    ten_file: str
    dinh_dang: str
    so_doan: int = 0
    so_tu: int = 0

    loai_van_ban: str | None = None
    so_ky_hieu: str | None = None
    co_quan_ban_hanh: str | None = None
    trich_yeu: str | None = None
    ngay_ban_hanh: str | None = None

    kho_giay: str | None = None
    da_qua_chuyen_doi: bool = False

    so_thay_doi_chua_chap_nhan: int = Field(
        default=0,
        description=(
            "Số dấu vết theo dõi thay đổi còn nằm trong file. Lớn hơn 0 nghĩa "
            "là file đang hiển thị cả chữ cũ lẫn chữ mới khi mở bằng Word."
        ),
    )


class DoanHienThi(BaseModel):
    """
    Một đoạn văn để hiển thị lại trên màn hình.

    Mang theo đủ thuộc tính trình bày để giao diện dựng lại gần đúng bản Word.
    Cố ý KHÔNG dựng lại y hệt: mục đích là để người dùng nhận ra đoạn nào là
    đoạn nào và thấy lỗi nằm ở đâu, không phải thay thế Word.
    """

    chi_so: int
    van_ban: str
    la_dong_trong: bool = False

    ma_thanh_phan: str | None = None
    ten_thanh_phan: str | None = None
    do_tin_cay: float = 0.0

    can_le: str | None = None
    in_dam: bool = False
    in_nghieng: bool = False
    co_chu_pt: float | None = None
    phong: str | None = None
    trong_bang: bool = False

    so_loi: int = Field(default=0, description="Số lỗi rơi vào đoạn này")


class TrangThaiSoSanh(str, Enum):
    KHOP = "khớp"                 # có mặt, đúng vị trí
    THIEU = "thiếu"               # mẫu có, văn bản không có
    KHONG_DUOC_CO = "không được có"   # văn bản có nhưng mẫu cấm, ví dụ tên loại ở công văn
    SAI_THU_TU = "sai thứ tự"     # có mặt nhưng đặt sai chỗ so với mẫu
    TUY_CHON_VANG = "không bắt buộc"  # mẫu ghi tùy chọn, văn bản không có — không phải lỗi


class DongSoSanh(BaseModel):
    """Một dòng trong bảng đối chiếu văn bản với mẫu."""

    ma_thanh_phan: str
    ten_thanh_phan: str
    trang_thai: TrangThaiSoSanh

    ben_toi: list[str] = Field(
        default_factory=list, description="Các đoạn trong văn bản của người dùng"
    )
    cac_chi_so_doan: list[int] = Field(default_factory=list)
    ben_mau: str | None = Field(default=None, description="Đoạn tương ứng ở mẫu")

    bat_buoc: bool = True
    ghi_chu: str | None = None
    khac_biet: list[str] = Field(
        default_factory=list, description="Khác biệt về trình bày so với quy định"
    )


class KetQuaSoSanh(BaseModel):
    """Kết quả đối chiếu một văn bản với mẫu bố cục của loại văn bản đó."""

    ma_mau: str
    ten_mau: str
    mo_ta: str | None = None
    tu_dong_nhan_dien: bool = Field(
        default=True,
        description="True khi hệ thống tự đoán loại; False khi người dùng tự chọn",
    )
    can_cu_quy_dinh: str = ""

    cac_dong: list[DongSoSanh] = Field(default_factory=list)

    so_thanh_phan_khop: int = 0
    so_thanh_phan_thieu: int = 0
    so_thanh_phan_sai_cho: int = 0


class MauVanBanTomTat(BaseModel):
    """Một mục trong danh sách mẫu để người dùng tự chọn."""

    ma: str
    ten: str
    mo_ta: str | None = None


class ThongKe(BaseModel):
    tong_so_loi: int = 0
    nghiem_trong: int = 0
    can_sua: int = 0
    nhac_nho: int = 0
    theo_nhom: dict[str, int] = Field(default_factory=dict)


class BaoCao(BaseModel):
    """Kết quả trả về cho một lượt kiểm tra."""

    thanh_cong: bool = True
    thong_bao_loi: str | None = None

    van_ban: ThongTinVanBan
    cac_loi: list[Loi] = Field(default_factory=list)
    thong_ke: ThongKe = Field(default_factory=ThongKe)

    cac_kiem_tra_da_chay: list[str] = Field(default_factory=list)
    cac_kiem_tra_chua_chay: list[str] = Field(
        default_factory=list,
        description="Các nhóm kiểm tra chưa bật ở giai đoạn hiện tại",
    )

    so_loi_tu_sua_duoc: int = 0
    so_loi_phai_sua_tay: int = 0
    ma_phien: str | None = Field(
        default=None,
        description="Mã của lượt kiểm tra, dùng khi gửi phản hồi đúng/sai",
    )

    noi_dung_van_ban: list[DoanHienThi] = Field(
        default_factory=list,
        description="Toàn văn để hiển thị lại, kèm nhãn thành phần thể thức",
    )
    so_sanh_mau: KetQuaSoSanh | None = Field(
        default=None,
        description="Đối chiếu với mẫu bố cục. None khi không đoán được loại văn bản.",
    )

    def tinh_thong_ke(self) -> None:
        tk = ThongKe(tong_so_loi=len(self.cac_loi))
        tu_sua = 0
        for loi in self.cac_loi:
            if loi.muc_do == MucDo.NGHIEM_TRONG:
                tk.nghiem_trong += 1
            elif loi.muc_do == MucDo.CAN_SUA:
                tk.can_sua += 1
            else:
                tk.nhac_nho += 1
            tk.theo_nhom[loi.nhom.value] = tk.theo_nhom.get(loi.nhom.value, 0) + 1
            if loi.tu_sua_duoc:
                tu_sua += 1
        self.thong_ke = tk
        self.so_loi_tu_sua_duoc = tu_sua
        self.so_loi_phai_sua_tay = len(self.cac_loi) - tu_sua

    def sap_xep_loi(self) -> None:
        """Nghiêm trọng lên đầu; cùng mức độ thì theo thứ tự xuất hiện."""
        self.cac_loi.sort(
            key=lambda l: (
                THU_TU_MUC_DO[l.muc_do],
                l.vi_tri.chi_so_doan if l.vi_tri.chi_so_doan is not None else 10**6,
            )
        )
