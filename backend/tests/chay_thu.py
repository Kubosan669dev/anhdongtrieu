"""
Chạy bộ kiểm tra trên các file thử và in báo cáo ra màn hình.

Chạy:  python -m tests.chay_thu
"""

from __future__ import annotations

import sys
from pathlib import Path

from app.service import LoiXuLyFile, kiem_tra_van_ban

MAU_SAC = {
    "nghiêm trọng": "\033[91m",  # đỏ
    "cần sửa": "\033[93m",       # vàng
    "nhắc nhở": "\033[96m",      # xanh nhạt
}
RESET = "\033[0m"
DAM = "\033[1m"


def in_bao_cao(duong_dan: Path) -> int:
    print()
    print("=" * 78)
    print(f"{DAM}KIỂM TRA: {duong_dan.name}{RESET}")
    print("=" * 78)

    try:
        bc = kiem_tra_van_ban(duong_dan)
    except LoiXuLyFile as e:
        print(f"  Không xử lý được: {e}")
        return 0

    vb = bc.van_ban
    print(f"  Loại văn bản  : {vb.loai_van_ban or '(không nhận diện được)'}")
    print(f"  Số, ký hiệu   : {vb.so_ky_hieu or '(không có)'}")
    print(f"  Cơ quan       : {vb.co_quan_ban_hanh or '(không nhận diện được)'}")
    print(f"  Ngày ban hành : {vb.ngay_ban_hanh or '(không nhận diện được)'}")
    print(f"  Khổ giấy      : {vb.kho_giay or '(không đọc được)'}")
    print(f"  Số đoạn / từ  : {vb.so_doan} đoạn, {vb.so_tu} từ")

    tk = bc.thong_ke
    print()
    print(
        f"  {DAM}Tổng: {tk.tong_so_loi} lỗi{RESET}  "
        f"— nghiêm trọng {tk.nghiem_trong}"
        f", cần sửa {tk.can_sua}"
        f", nhắc nhở {tk.nhac_nho}"
    )
    print("-" * 78)

    for i, loi in enumerate(bc.cac_loi, 1):
        mau = MAU_SAC.get(loi.muc_do.value, "")
        vi_tri = ""
        if loi.vi_tri.chi_so_doan is not None:
            vi_tri = f"  [đoạn {loi.vi_tri.chi_so_doan + 1}]"
        xac_nhan = "  ⚠ cần người xác nhận" if loi.can_nguoi_xac_nhan else ""

        print(f"{i:2d}. {mau}[{loi.muc_do.value}]{RESET} {DAM}{loi.tieu_de}{RESET}{vi_tri}{xac_nhan}")
        print(f"    {loi.mo_ta}")
        if loi.goi_y:
            print(f"    → {loi.goi_y}")
        if loi.vi_tri.trich_doan:
            print(f"    « {loi.vi_tri.trich_doan} »")
        print(f"    Căn cứ: {loi.can_cu_quy_dinh}")
        print()

    return tk.tong_so_loi


def thu_muc_mac_dinh() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    trong_docker = Path("/srv/data/mau-thu")
    if trong_docker.exists():
        return trong_docker
    return Path(__file__).resolve().parents[2] / "data" / "mau-thu"


if __name__ == "__main__":
    thu_muc = thu_muc_mac_dinh()
    cac_file = sorted(thu_muc.glob("*.docx"))

    if not cac_file:
        print(f"Không có file .docx nào trong {thu_muc}")
        print("Chạy trước: python -m tests.tao_van_ban_thu")
        sys.exit(1)

    for f in cac_file:
        in_bao_cao(f)
