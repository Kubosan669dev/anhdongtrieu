"""
Thử Nhóm F — đối chiếu bố cục văn bản với mẫu.

Chạy:  python -m tests.chay_thu_doi_chieu

Ba điều bài thử này bảo đảm:

  1. Văn bản đúng thể thức phải KHỚP hết, không báo thiếu thành phần nào.
     Đây là chốt chống báo khống, cùng nguyên tắc với các bài thử khác.

  2. Máy đoán đúng loại văn bản từ dòng tên loại.

  3. Ép đối chiếu sai mẫu thì phải phát hiện được. Đem một tờ trình đối chiếu
     với mẫu công văn thì bắt buộc phải báo hai điều: thiếu trích yếu "V/v",
     và có dòng tên loại mà công văn không được có. Nếu bài thử này im lặng
     nghĩa là bảng đối chiếu không thực sự so cái gì cả.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from app.checkers.nhom_f import danh_sach_mau
from app.service import kiem_tra_van_ban, so_sanh_van_ban_voi_mau

XANH = "\033[92m"
DO = "\033[91m"
DAM = "\033[1m"
HET = "\033[0m"


def thu_muc_mau() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    if os.environ.get("TROLYVB_THU_MUC_DU_LIEU"):
        return Path(os.environ["TROLYVB_THU_MUC_DU_LIEU"]) / "mau-thu"
    trong_docker = Path("/srv/data")
    if trong_docker.exists():
        return trong_docker / "mau-thu"
    return Path(__file__).resolve().parents[2] / "data" / "mau-thu"


def bao_dat(dieu_kien: bool, mo_ta: str) -> bool:
    dau = f"{XANH}✓{HET}" if dieu_kien else f"{DO}✗{HET}"
    print(f"  {dau} {mo_ta}")
    return dieu_kien


def main() -> int:
    thu_muc = thu_muc_mau()
    tat_ca_dat = True

    print("=" * 78)
    print(f"{DAM}ĐỐI CHIẾU BỐ CỤC VỚI MẪU{HET}")
    print("=" * 78)

    cac_mau = danh_sach_mau()
    print(f"  Số mẫu trong cấu hình : {len(cac_mau)}")
    print(f"  Gồm: {', '.join(m.ten for m in cac_mau)}")
    print()

    # --- 1 & 2. Văn bản đúng thể thức -------------------------------------
    duong_dan = thu_muc / "to-trinh-dung.docx"
    if not duong_dan.exists():
        print(f"{DO}Chưa có {duong_dan}. Chạy: python -m tests.tao_van_ban_thu{HET}")
        return 1

    print(f"{DAM}Văn bản đúng thể thức — to-trinh-dung.docx{HET}")
    bao_cao = kiem_tra_van_ban(duong_dan)
    ss = bao_cao.so_sanh_mau

    tat_ca_dat &= bao_dat(ss is not None, "Nhận diện được loại văn bản")
    if ss is None:
        return 1

    tat_ca_dat &= bao_dat(ss.ma_mau == "to_trinh", f"Đoán đúng là Tờ trình (được: {ss.ma_mau})")
    tat_ca_dat &= bao_dat(
        ss.so_thanh_phan_thieu == 0,
        f"Không báo thiếu thành phần nào (thiếu: {ss.so_thanh_phan_thieu})",
    )
    tat_ca_dat &= bao_dat(
        ss.so_thanh_phan_sai_cho == 0,
        f"Không báo sai chỗ (sai chỗ: {ss.so_thanh_phan_sai_cho})",
    )
    tat_ca_dat &= bao_dat(
        ss.so_thanh_phan_khop >= 12,
        f"Khớp đủ các thành phần chính (khớp: {ss.so_thanh_phan_khop})",
    )
    # `so_doan` chỉ đếm đoạn có chữ, còn danh sách hiển thị cố ý GIỮ CẢ dòng
    # trống — thiếu chúng thì bản dựng lại mất hết khoảng cách và không còn
    # nhận ra là văn bản nữa.
    so_doan_co_chu = sum(1 for d in bao_cao.noi_dung_van_ban if not d.la_dong_trong)
    tat_ca_dat &= bao_dat(
        so_doan_co_chu == bao_cao.van_ban.so_doan,
        f"Trả về đủ đoạn có chữ ({so_doan_co_chu}/{bao_cao.van_ban.so_doan})",
    )
    tat_ca_dat &= bao_dat(
        len(bao_cao.noi_dung_van_ban) > so_doan_co_chu,
        f"Giữ cả dòng trống để dựng lại đúng bố cục "
        f"({len(bao_cao.noi_dung_van_ban) - so_doan_co_chu} dòng trống)",
    )
    print()

    # --- 3. Ép đối chiếu sai mẫu ------------------------------------------
    print(f"{DAM}Ép tờ trình đối chiếu với mẫu Công văn{HET}")
    print("  (phải phát hiện được, nếu im lặng là bảng đối chiếu không so gì cả)")
    sai_mau = so_sanh_van_ban_voi_mau(duong_dan, ma_mau="cong_van")

    tat_ca_dat &= bao_dat(sai_mau is not None, "Vẫn đối chiếu được khi người dùng tự chọn mẫu")
    if sai_mau is None:
        return 1

    tat_ca_dat &= bao_dat(
        not sai_mau.tu_dong_nhan_dien,
        "Ghi nhận đây là mẫu do người dùng chọn, không phải máy đoán",
    )

    trang_thai = {d.ma_thanh_phan: d.trang_thai.value for d in sai_mau.cac_dong}
    tat_ca_dat &= bao_dat(
        trang_thai.get("trich_yeu_cong_van") == "thiếu",
        "Báo thiếu trích yếu dạng V/v mà công văn bắt buộc phải có",
    )
    tat_ca_dat &= bao_dat(
        trang_thai.get("ten_loai_van_ban") == "không được có",
        "Báo dòng tên loại là thứ công văn không được có",
    )
    print()

    # --- 4. Văn bản thiếu thành phần --------------------------------------
    duong_dan_thieu = thu_muc / "bao-cao-nhay-cam.docx"
    if duong_dan_thieu.exists():
        print(f"{DAM}Văn bản thiếu thành phần — bao-cao-nhay-cam.docx{HET}")
        bc = kiem_tra_van_ban(duong_dan_thieu)
        ss2 = bc.so_sanh_mau
        tat_ca_dat &= bao_dat(ss2 is not None, "Nhận diện được loại văn bản")
        if ss2 is not None:
            thieu = [
                d.ten_thanh_phan
                for d in ss2.cac_dong
                if d.trang_thai.value == "thiếu"
            ]
            tat_ca_dat &= bao_dat(
                len(thieu) > 0,
                f"Phát hiện thành phần còn thiếu: {', '.join(thieu) or '(không có)'}",
            )
        print()

    print("=" * 78)
    if tat_ca_dat:
        print(f"{XANH}✓ Toàn bộ phép thử đối chiếu đều đạt.{HET}")
        return 0
    print(f"{DO}✗ Có phép thử không đạt — xem các dòng đánh dấu ✗ ở trên.{HET}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
