"""
Điều phối một lượt kiểm tra: nhận file vào, chạy các nhóm kiểm tra, trả báo cáo.

Giai đoạn hiện tại bật Nhóm A (thể thức) và phần chính tả theo cụm từ cố định
của Nhóm B. Các nhóm còn lại khai báo sẵn ở `CAC_NHOM_CHUA_BAT` để giao diện
hiển thị rõ cho người dùng biết cái gì đã kiểm và cái gì chưa — không để họ
tưởng nhầm là văn bản đã được soát toàn diện.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from .checkers.nhom_a import kiem_tra_the_thuc
from .checkers.nhom_b import kiem_tra_chinh_ta
from .checkers.nhom_c import doi_soat_can_cu
from .checkers.nhom_d import kiem_tra_can_cu_thieu
from .checkers.nhom_e import kiem_tra_nhay_cam
from .checkers.nhom_f import so_sanh_voi_mau
from .checkers.so_ky_hieu_can_cu import kiem_tra_so_ky_hieu_va_can_cu
from .docs.components import (
    CO_QUAN_BAN_HANH,
    DIA_DANH_NGAY_THANG,
    SO_KY_HIEU,
    TEN_LOAI,
    TRICH_YEU,
    ThanhPhanNhanDien,
    nhan_dien_thanh_phan,
)
from .docs.docx_fixer import KetQuaSua, sua_docx
from .docs.docx_reader import TaiLieu, doc_docx
from .models import BaoCao, DoanHienThi, KetQuaSoSanh, Loi, ThongTinVanBan
from .rules.loader import (
    nap_bang_can_cu,
    nap_bo_quy_tac,
    nap_cau_hinh_chinh_ta,
    nap_cau_hinh_don_vi,
    nap_cau_hinh_nhay_cam,
    nap_mau_van_ban,
)

CAC_NHOM_DA_BAT = [
    "Nhóm A — Thể thức và kỹ thuật trình bày",
    "Nhóm A — Cấu trúc số, ký hiệu và cách ghi ngày tháng",
    "Nhóm A — Trật tự căn cứ pháp lý",
    "Nhóm A — Cơ quan đã giải thể và tên đơn vị khác",
    "Nhóm B — Cụm từ hành chính viết sai",
    "Nhóm B — Dấu câu, khoảng trắng, lặp từ",
    "Nhóm B — Thiếu dấu tiếng Việt và cấu trúc âm tiết",
    "Nhóm B — Viết hoa danh từ riêng và đầu câu",
    "Nhóm C — Đối soát căn cứ pháp lý với kho văn bản",
    "Nhóm D — Căn cứ bắt buộc theo loại văn bản",
    "Nhóm D — Gợi ý căn cứ theo lĩnh vực (dữ liệu chưa kiểm chứng)",
    "Nhóm E — Dấu độ mật và dữ liệu cá nhân",
    "Nhóm F — Đối chiếu bố cục với mẫu theo loại văn bản",
]

CAC_NHOM_CHUA_BAT = [
    "Nhóm C — Đối soát tự động trạng thái hiệu lực từ CSDL Bộ Tư pháp (cần xin phép)",
    "Nhóm D — Bảng căn cứ theo từng loại việc cụ thể (cần văn thư của phường soạn)",
    "Nhóm F — So sánh với chính bản gốc đã ban hành (giai đoạn 4)",
]

# Các lỗi mà chức năng "tải file đã sửa" xử lý được: có đáp án duy nhất
# và không đụng tới ý nghĩa văn bản.
MA_LOI_TU_SUA_DUOC = (
    "A.kho_giay",
    "A.le_",
    "A.phong_chu",
    "A.co_chu.",
    "A.in_dam",
    "A.in_nghieng",
    "A.gian_dong",
    "A.thut_dau_dong",
    "A.cach_doan",
    "A.ngay_thang.thieu_so_0",
    "B.cum_tu_co_dinh",
)

DINH_DANG_HO_TRO = {".docx", ".doc"}

MAU_LAY_KY_HIEU = re.compile(r"S[ốô]\s*:?\s*([^\s,;]+)", re.IGNORECASE)
MAU_LAY_NGAY = re.compile(
    r"ng[àa]y\s+(\d{1,2})\s+th[áa]ng\s+(\d{1,2})\s+n[ăa]m\s+(\d{4})",
    re.IGNORECASE,
)


class LoiXuLyFile(Exception):
    """Lỗi không đọc được file — trả về cho người dùng bằng tiếng Việt."""


def chuyen_doc_sang_docx(duong_dan: Path) -> tuple[Path, bool]:
    """
    Chuyển file .doc (Word 97-2003) sang .docx bằng LibreOffice không giao diện.

    Trả về (đường dẫn file docx, có qua chuyển đổi hay không).
    Chuyển đổi có thể làm lệch nhẹ lề và giãn dòng, nên cờ thứ hai được đưa vào
    báo cáo để người dùng biết mà cân nhắc.
    """
    if duong_dan.suffix.lower() != ".doc":
        return duong_dan, False

    if shutil.which("soffice") is None:
        raise LoiXuLyFile(
            "Máy chủ chưa cài LibreOffice nên chưa đọc được file .doc đời cũ. "
            "Cách xử lý nhanh: mở file bằng Word rồi lưu lại dưới dạng .docx."
        )

    thu_muc_ra = Path(tempfile.mkdtemp(prefix="trolyvb_convert_"))
    try:
        subprocess.run(
            [
                "soffice",
                "--headless",
                "--convert-to",
                "docx",
                "--outdir",
                str(thu_muc_ra),
                str(duong_dan),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired as e:
        raise LoiXuLyFile("Chuyển đổi file .doc quá lâu, đã dừng lại.") from e
    except subprocess.CalledProcessError as e:
        raise LoiXuLyFile(
            "Không chuyển đổi được file .doc. File có thể bị hỏng "
            "hoặc đang được mở ở chương trình khác."
        ) from e

    ket_qua = list(thu_muc_ra.glob("*.docx"))
    if not ket_qua:
        raise LoiXuLyFile("Chuyển đổi file .doc không tạo ra kết quả.")
    return ket_qua[0], True


def _trich_thong_tin_van_ban(
    tai_lieu: TaiLieu,
    thanh_phan: dict,
    ten_file: str,
    dinh_dang: str,
    da_chuyen_doi: bool,
) -> ThongTinVanBan:
    thong_tin = ThongTinVanBan(
        ten_file=ten_file,
        dinh_dang=dinh_dang,
        so_doan=sum(1 for d in tai_lieu.cac_doan if not d.la_dong_trong),
        so_tu=len(tai_lieu.toan_van.split()),
        da_qua_chuyen_doi=da_chuyen_doi,
        so_thay_doi_chua_chap_nhan=tai_lieu.so_thay_doi_chua_chap_nhan,
    )

    if tai_lieu.trang.rong_mm and tai_lieu.trang.cao_mm:
        thong_tin.kho_giay = (
            f"{tai_lieu.trang.rong_mm}×{tai_lieu.trang.cao_mm} mm "
            f"({tai_lieu.trang.huong})"
        )

    for chi_so, nd in thanh_phan.items():
        noi_dung = tai_lieu.cac_doan[chi_so].van_ban.strip()
        if nd.ma_thanh_phan == TEN_LOAI and not thong_tin.loai_van_ban:
            thong_tin.loai_van_ban = noi_dung
        elif nd.ma_thanh_phan == SO_KY_HIEU and not thong_tin.so_ky_hieu:
            khop = MAU_LAY_KY_HIEU.search(noi_dung)
            thong_tin.so_ky_hieu = khop.group(1) if khop else noi_dung
        elif nd.ma_thanh_phan == CO_QUAN_BAN_HANH and not thong_tin.co_quan_ban_hanh:
            thong_tin.co_quan_ban_hanh = noi_dung
        elif nd.ma_thanh_phan == TRICH_YEU and not thong_tin.trich_yeu:
            thong_tin.trich_yeu = noi_dung
        elif nd.ma_thanh_phan == DIA_DANH_NGAY_THANG and not thong_tin.ngay_ban_hanh:
            khop = MAU_LAY_NGAY.search(noi_dung)
            if khop:
                ngay, thang, nam = khop.groups()
                thong_tin.ngay_ban_hanh = (
                    f"{int(ngay):02d}/{int(thang):02d}/{nam}"
                )

    return thong_tin


@dataclass
class KetQuaPhanTich:
    """Kết quả đọc và phân tích một file, dùng lại được cho cả việc sửa."""

    tai_lieu: TaiLieu
    thanh_phan: dict[int, ThanhPhanNhanDien]
    duong_dan_docx: Path
    da_chuyen_doi: bool
    duoi_goc: str


def _phan_tich(duong_dan: Path) -> KetQuaPhanTich:
    """Đọc file và nhận diện thành phần — phần dùng chung của kiểm tra và sửa."""
    duoi = duong_dan.suffix.lower()

    if duoi not in DINH_DANG_HO_TRO:
        raise LoiXuLyFile(
            f"Định dạng {duoi or 'không rõ'} chưa được hỗ trợ ở giai đoạn này. "
            f"Hiện nhận file .docx và .doc. "
            f"Các định dạng .xlsx, .pdf và bản scan sẽ bổ sung ở giai đoạn sau."
        )

    duong_dan_docx, da_chuyen_doi = chuyen_doc_sang_docx(duong_dan)

    try:
        tai_lieu = doc_docx(duong_dan_docx)
    except Exception as e:
        raise LoiXuLyFile(
            "Không đọc được nội dung file. File có thể bị hỏng, "
            "được đặt mật khẩu, hoặc không phải file Word hợp lệ."
        ) from e

    tai_lieu.da_qua_chuyen_doi = da_chuyen_doi

    return KetQuaPhanTich(
        tai_lieu=tai_lieu,
        thanh_phan=nhan_dien_thanh_phan(tai_lieu),
        duong_dan_docx=duong_dan_docx,
        da_chuyen_doi=da_chuyen_doi,
        duoi_goc=duoi,
    )


def _danh_dau_tu_sua_duoc(cac_loi: list[Loi]) -> None:
    """
    Đánh dấu lỗi nào chức năng tải file đã sửa xử lý được.

    Các lỗi Nhóm B về dấu câu tự đặt cờ này theo cấu hình (quy tắc nào có
    chuỗi thay thế thì sửa được), nên ở đây không ghi đè chúng.
    """
    for loi in cac_loi:
        if not loi.tu_sua_duoc:
            loi.tu_sua_duoc = loi.ma.startswith(MA_LOI_TU_SUA_DUOC)


def kiem_tra_van_ban(
    duong_dan: str | Path,
    ten_file_goc: str | None = None,
    ma_mau: str | None = None,
) -> BaoCao:
    """
    Điểm vào chính: nhận đường dẫn file, trả về báo cáo đầy đủ.

    `ma_mau` để trống thì tự đoán loại văn bản từ dòng tên loại; người dùng
    chọn mẫu khác ở giao diện thì truyền mã vào đây.
    """
    duong_dan = Path(duong_dan)
    ten_hien_thi = ten_file_goc or duong_dan.name

    pt = _phan_tich(duong_dan)

    quy_tac = nap_bo_quy_tac()
    cau_hinh_don_vi = nap_cau_hinh_don_vi()
    cau_hinh_nhay_cam = nap_cau_hinh_nhay_cam()
    cau_hinh_chinh_ta = nap_cau_hinh_chinh_ta()

    cac_loi: list[Loi] = []
    cac_loi += kiem_tra_the_thuc(pt.tai_lieu, pt.thanh_phan, quy_tac)
    cac_loi += kiem_tra_so_ky_hieu_va_can_cu(
        pt.tai_lieu, pt.thanh_phan, quy_tac, cau_hinh_don_vi
    )
    cac_loi += kiem_tra_chinh_ta(
        pt.tai_lieu,
        pt.thanh_phan,
        cau_hinh_chinh_ta,
        cau_hinh_don_vi.get("tu_dien_rieng", []),
    )
    cac_loi += kiem_tra_nhay_cam(pt.tai_lieu, cau_hinh_nhay_cam)
    cac_loi += doi_soat_can_cu(pt.tai_lieu, pt.thanh_phan)
    cac_loi += kiem_tra_can_cu_thieu(pt.tai_lieu, pt.thanh_phan, nap_bang_can_cu())

    # Nguồn đã qua chuyển đổi thì lề và giãn dòng có thể lệch,
    # nên hạ các kết luận đó xuống mức cần người xác nhận.
    if pt.da_chuyen_doi:
        for loi in cac_loi:
            if loi.ma.startswith(("A.le_", "A.gian_dong", "A.thut_dau_dong")):
                loi.can_nguoi_xac_nhan = True

    _danh_dau_tu_sua_duoc(cac_loi)

    bao_cao = BaoCao(
        van_ban=_trich_thong_tin_van_ban(
            pt.tai_lieu, pt.thanh_phan, ten_hien_thi, pt.duoi_goc, pt.da_chuyen_doi
        ),
        cac_loi=cac_loi,
        cac_kiem_tra_da_chay=CAC_NHOM_DA_BAT,
        cac_kiem_tra_chua_chay=CAC_NHOM_CHUA_BAT,
        ma_phien=uuid.uuid4().hex[:12],
        noi_dung_van_ban=dung_noi_dung_hien_thi(
            pt.tai_lieu, pt.thanh_phan, cac_loi
        ),
        so_sanh_mau=so_sanh_voi_mau(
            pt.tai_lieu, pt.thanh_phan, quy_tac, cac_loi, ma_mau
        ),
    )
    bao_cao.sap_xep_loi()
    bao_cao.tinh_thong_ke()
    return bao_cao


def dung_noi_dung_hien_thi(
    tai_lieu: TaiLieu,
    thanh_phan: dict[int, ThanhPhanNhanDien],
    cac_loi: list[Loi],
) -> list[DoanHienThi]:
    """
    Dựng danh sách đoạn để giao diện hiển thị lại văn bản.

    Mang theo thuộc tính trình bày để màn hình dựng lại GẦN ĐÚNG bản Word.
    Cố ý không dựng y hệt — mục đích là để người dùng nhận ra đoạn nào là đoạn
    nào và thấy lỗi nằm ở chỗ nào, chứ không thay thế Word.

    Cũng đếm sẵn số lỗi rơi vào từng đoạn, để giao diện đánh dấu ngay bên lề
    mà không phải dò lại toàn bộ danh sách lỗi cho mỗi đoạn.
    """
    ten_hien_thi = nap_mau_van_ban().get("ten_thanh_phan", {})

    dem_loi: dict[int, int] = {}
    for loi in cac_loi:
        chi_so = loi.vi_tri.chi_so_doan
        if chi_so is not None:
            dem_loi[chi_so] = dem_loi.get(chi_so, 0) + 1

    ket_qua: list[DoanHienThi] = []
    for doan in tai_lieu.cac_doan:
        nd = thanh_phan.get(doan.chi_so)
        ma = nd.ma_thanh_phan if nd else None
        ket_qua.append(
            DoanHienThi(
                chi_so=doan.chi_so,
                van_ban=doan.van_ban,
                la_dong_trong=doan.la_dong_trong,
                ma_thanh_phan=ma,
                ten_thanh_phan=ten_hien_thi.get(ma) if ma else None,
                do_tin_cay=nd.do_tin_cay if nd else 0.0,
                can_le=doan.can_le,
                in_dam=doan.chu.in_dam,
                in_nghieng=doan.chu.in_nghieng,
                co_chu_pt=doan.chu.co_chu_pt,
                phong=doan.chu.phong,
                trong_bang=doan.trong_bang,
                so_loi=dem_loi.get(doan.chi_so, 0),
            )
        )
    return ket_qua


def so_sanh_van_ban_voi_mau(
    duong_dan: str | Path, ma_mau: str | None = None
) -> KetQuaSoSanh | None:
    """
    Chỉ chạy phần đối chiếu bố cục, dùng khi người dùng đổi mẫu ở giao diện.

    Vẫn chạy Nhóm A vì bảng đối chiếu có nhắc lại các khác biệt về trình bày;
    thiếu nó thì cột "khác biệt" trống trơn và người dùng tưởng là không sao.
    """
    pt = _phan_tich(Path(duong_dan))
    quy_tac = nap_bo_quy_tac()
    cac_loi = kiem_tra_the_thuc(pt.tai_lieu, pt.thanh_phan, quy_tac)
    return so_sanh_voi_mau(
        pt.tai_lieu, pt.thanh_phan, quy_tac, cac_loi, ma_mau
    )


def sua_van_ban(
    duong_dan: str | Path,
    duong_dan_ra: str | Path,
    theo_doi_thay_doi: bool = True,
) -> KetQuaSua:
    """
    Sinh bản .docx đã chuẩn hóa thể thức.

    Chỉ sửa những lỗi có đáp án duy nhất. Các lỗi cần người quyết định —
    số ký hiệu, thứ tự căn cứ, tên đơn vị sai, cơ quan đã giải thể — cố ý
    để nguyên và liệt kê trong `phai_sua_tay`.
    """
    pt = _phan_tich(Path(duong_dan))
    return sua_docx(
        pt.duong_dan_docx,
        Path(duong_dan_ra),
        pt.tai_lieu,
        pt.thanh_phan,
        nap_bo_quy_tac(),
        nap_cau_hinh_chinh_ta(),
        theo_doi_thay_doi=theo_doi_thay_doi,
    )
