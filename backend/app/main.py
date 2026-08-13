"""
Máy chủ API của trợ lý kiểm tra văn bản.

Chạy hoàn toàn trong mạng nội bộ. Không gọi bất kỳ dịch vụ bên ngoài nào —
file tải lên được xử lý tại chỗ rồi xóa, nội dung không rời khỏi máy chủ.
"""

from __future__ import annotations

import base64
import json
import logging
import shutil
import tempfile
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .models import BaoCao, KetQuaSoSanh, MauVanBanTomTat
from .phan_hoi import (
    KetQuaGhiPhanHoi,
    PhanHoi,
    ThongKePhanHoi,
    doc_thong_ke,
    ghi_phan_hoi,
)
from .checkers.nhom_f import danh_sach_mau
from .rules.loader import nap_bo_quy_tac, nap_cau_hinh_don_vi, xoa_bo_nho_dem
from .service import (
    DINH_DANG_HO_TRO,
    LoiXuLyFile,
    kiem_tra_van_ban,
    so_sanh_van_ban_voi_mau,
    sua_van_ban,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
)
log = logging.getLogger("trolyvb")

# Giới hạn 25 MB — đủ cho văn bản hành chính kể cả có ảnh chèn vào
GIOI_HAN_DUNG_LUONG = 25 * 1024 * 1024

app = FastAPI(
    title="Trợ lý kiểm tra văn bản hành chính",
    description=(
        "Kiểm tra thể thức theo Nghị định 30/2020/NĐ-CP, cấu trúc số ký hiệu, "
        "trật tự căn cứ pháp lý và các cơ quan đã giải thể sau sắp xếp bộ máy."
    ),
    version="0.1.0",
)

# Chỉ mở cho giao diện chạy trong mạng nội bộ.
#
# Phải phủ đủ CẢ BA dải địa chỉ riêng, không chỉ 192.168:
#
#     192.168.0.0/16     phổ biến nhất ở văn phòng nhỏ
#     10.0.0.0/8         mạng cơ quan lớn
#     172.16.0.0/12      tức 172.16 đến 172.31 — một số router văn phòng dùng
#
# Thiếu một dải là hỏng khi triển khai vào đúng mạng dùng dải đó, mà biểu hiện
# rất khó đoán: máy chủ chạy bình thường, mở trang được, nhưng bấm kiểm tra thì
# báo "không kết nối được máy chủ". Đã thử thiếu dải 172 một lần.
#
# Cũng cho phép tên máy không có dấu chấm (ví dụ http://may-chu-phuong:3000) —
# dạng tên này không định tuyến ra internet được nên vẫn nằm trong nội bộ.
DAI_NOI_BO = (
    r"http://("
    r"localhost"
    r"|127\.0\.0\.1"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
    r"|[a-zA-Z0-9][a-zA-Z0-9-]*"
    r")(:\d+)?"
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=DAI_NOI_BO,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Để trình duyệt đọc được tên file và bản tóm tắt việc đã sửa
    expose_headers=["Content-Disposition", "X-Tom-Tat-Sua"],
)


def _kiem_tra_dinh_dang(ten_goc: str) -> str:
    duoi = Path(ten_goc).suffix.lower()
    if duoi not in DINH_DANG_HO_TRO:
        raise HTTPException(
            status_code=415,
            detail=(
                f"Chưa hỗ trợ định dạng {duoi or 'không rõ'}. "
                f"Hiện nhận file .docx và .doc."
            ),
        )
    return duoi


async def _luu_file_tam(file: UploadFile, duoi: str) -> tuple[Path, Path]:
    noi_dung = await file.read()
    if len(noi_dung) > GIOI_HAN_DUNG_LUONG:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File lớn hơn giới hạn "
                f"{GIOI_HAN_DUNG_LUONG // (1024 * 1024)} MB."
            ),
        )
    if not noi_dung:
        raise HTTPException(status_code=400, detail="File rỗng.")

    thu_muc = Path(tempfile.mkdtemp(prefix="trolyvb_"))
    duong_dan = thu_muc / f"vanban{duoi}"
    duong_dan.write_bytes(noi_dung)
    return thu_muc, duong_dan


def _don_thu_muc(thu_muc: Path) -> None:
    try:
        shutil.rmtree(thu_muc, ignore_errors=True)
    except OSError:
        log.warning("Không xóa được thư mục tạm %s", thu_muc)


@app.get("/api/suc-khoe")
def suc_khoe() -> dict:
    """Kiểm tra máy chủ còn sống và bộ quy tắc nạp được không."""
    quy_tac = nap_bo_quy_tac()
    don_vi = nap_cau_hinh_don_vi()
    return {
        "trang_thai": "đang chạy",
        "bo_quy_tac": quy_tac.thong_tin,
        "don_vi": don_vi.get("don_vi_su_dung", {}),
        "dinh_dang_ho_tro": sorted(DINH_DANG_HO_TRO),
    }


@app.post("/api/nap-lai-cau-hinh")
def nap_lai_cau_hinh() -> dict:
    """Nạp lại file quy tắc sau khi sửa, không phải khởi động lại máy chủ."""
    xoa_bo_nho_dem()
    quy_tac = nap_bo_quy_tac()
    return {
        "thanh_cong": True,
        "thong_bao": "Đã nạp lại bộ quy tắc.",
        "bo_quy_tac": quy_tac.thong_tin,
    }


@app.get("/api/danh-sach-mau", response_model=list[MauVanBanTomTat])
def danh_sach_mau_van_ban() -> list[MauVanBanTomTat]:
    """Danh sách mẫu bố cục để người dùng tự chọn khi máy đoán không đúng."""
    return danh_sach_mau()


@app.post("/api/so-sanh", response_model=KetQuaSoSanh | None)
async def so_sanh(
    file: UploadFile = File(...),
    ma_mau: str | None = None,
) -> KetQuaSoSanh | None:
    """
    Đối chiếu bố cục văn bản với mẫu.

    Dùng khi người dùng đổi mẫu ở giao diện. Lượt kiểm tra đầu tiên đã trả
    sẵn kết quả đối chiếu theo mẫu tự đoán rồi, không cần gọi thêm.
    """
    ten_goc = file.filename or "khong-ro-ten"
    duoi = _kiem_tra_dinh_dang(ten_goc)
    thu_muc_tam, duong_dan_tam = await _luu_file_tam(file, duoi)

    try:
        return so_sanh_van_ban_voi_mau(duong_dan_tam, ma_mau=ma_mau)
    except LoiXuLyFile as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception:
        log.exception("Lỗi khi đối chiếu mẫu cho %s", ten_goc)
        raise HTTPException(
            status_code=500, detail="Máy chủ gặp lỗi khi đối chiếu mẫu."
        ) from None
    finally:
        _don_thu_muc(thu_muc_tam)


@app.post("/api/kiem-tra", response_model=BaoCao)
async def kiem_tra(
    file: UploadFile = File(...),
    ma_mau: str | None = None,
) -> BaoCao:
    """
    Nhận một file văn bản, chạy kiểm tra, trả về báo cáo lỗi.

    File tạm bị xóa ngay sau khi xử lý xong — không lưu lại nội dung văn bản
    trên máy chủ ở giai đoạn này.
    """
    ten_goc = file.filename or "khong-ro-ten"
    duoi = _kiem_tra_dinh_dang(ten_goc)
    thu_muc_tam, duong_dan_tam = await _luu_file_tam(file, duoi)

    try:
        bao_cao = kiem_tra_van_ban(
            duong_dan_tam, ten_file_goc=ten_goc, ma_mau=ma_mau
        )
        log.info(
            "Đã kiểm tra %s — %d lỗi (%d nghiêm trọng, %d tự sửa được)",
            ten_goc,
            bao_cao.thong_ke.tong_so_loi,
            bao_cao.thong_ke.nghiem_trong,
            bao_cao.so_loi_tu_sua_duoc,
        )
        return bao_cao

    except LoiXuLyFile as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception:
        log.exception("Lỗi không lường trước khi kiểm tra %s", ten_goc)
        raise HTTPException(
            status_code=500,
            detail=(
                "Máy chủ gặp lỗi khi xử lý file. "
                "Vui lòng thử lại hoặc báo cho quản trị viên."
            ),
        ) from None
    finally:
        # Xóa sạch file tạm dù thành công hay thất bại
        _don_thu_muc(thu_muc_tam)


@app.post("/api/sua-va-tai-ve")
async def sua_va_tai_ve(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    theo_doi_thay_doi: bool = True,
) -> FileResponse:
    """
    Trả về bản .docx đã chuẩn hóa thể thức.

    Mặc định bật chế độ theo dõi thay đổi của Word, để người dùng mở ra là
    thấy từng chỗ đã sửa và tự bấm chấp nhận hoặc từ chối. Truyền
    `theo_doi_thay_doi=false` nếu muốn file sạch, không có dấu vết.

    Chỉ sửa những lỗi có đáp án duy nhất. Danh sách việc còn phải sửa tay
    được trả về trong tiêu đề phản hồi `X-Tom-Tat-Sua`.
    """
    ten_goc = file.filename or "van-ban.docx"
    duoi = _kiem_tra_dinh_dang(ten_goc)
    thu_muc_tam, duong_dan_tam = await _luu_file_tam(file, duoi)

    # Thư mục tạm chỉ được xóa SAU khi phản hồi đã gửi xong,
    # vì file trả về vẫn nằm trong đó
    background.add_task(_don_thu_muc, thu_muc_tam)

    ten_ra = f"{Path(ten_goc).stem} - da-sua.docx"
    duong_dan_ra = thu_muc_tam / ten_ra

    try:
        kq = sua_van_ban(
            duong_dan_tam, duong_dan_ra, theo_doi_thay_doi=theo_doi_thay_doi
        )
    except LoiXuLyFile as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception:
        log.exception("Lỗi khi sửa file %s", ten_goc)
        raise HTTPException(
            status_code=500,
            detail="Máy chủ gặp lỗi khi tạo file đã sửa.",
        ) from None

    log.info(
        "Đã sửa %s — %d thay đổi, %d loại việc",
        ten_goc,
        kq.so_thay_doi,
        len(kq.da_sua),
    )

    tom_tat = json.dumps(
        {
            "so_thay_doi": kq.so_thay_doi,
            "da_sua": kq.da_sua,
            "phai_sua_tay": kq.phai_sua_tay,
        },
        ensure_ascii=False,
    )

    return FileResponse(
        path=duong_dan_ra,
        filename=ten_ra,
        media_type=(
            "application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document"
        ),
        headers={
            # Tiêu đề HTTP chỉ nhận ký tự ASCII nên phải mã hóa base64
            "X-Tom-Tat-Sua": base64.b64encode(
                tom_tat.encode("utf-8")
            ).decode("ascii"),
        },
    )


@app.post("/api/phan-hoi", response_model=KetQuaGhiPhanHoi)
def gui_phan_hoi(phan_hoi: PhanHoi) -> KetQuaGhiPhanHoi:
    """
    Ghi nhận người dùng bấm đúng hay báo nhầm trên một cảnh báo.

    Dữ liệu này dùng ngay để chỉnh bộ quy tắc cho bớt báo nhầm, và về lâu dài
    là tài sản để huấn luyện mô hình nhỏ chạy nội bộ nếu phường cần.
    """
    return ghi_phan_hoi(phan_hoi)


@app.get("/api/thong-ke-phan-hoi", response_model=ThongKePhanHoi)
def thong_ke_phan_hoi() -> ThongKePhanHoi:
    """
    Tổng hợp phản hồi trong tháng.

    Danh sách `cac_quy_tac_hay_bao_nham` chính là việc cần làm: quy tắc nào
    bị báo nhầm nhiều thì sửa lại trong file cấu hình.
    """
    return doc_thong_ke()
