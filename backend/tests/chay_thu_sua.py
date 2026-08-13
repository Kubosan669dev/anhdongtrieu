"""
Thử bộ sửa file .docx.

Kiểm ba việc:
  1. Sinh ra được file đã sửa, và file đó mở lại được (không hỏng cấu trúc)
  2. Chạy kiểm tra lại trên file đã sửa thì các lỗi tự sửa được phải biến mất
  3. Các lỗi cần người quyết định phải CÒN NGUYÊN — máy không được tự ý sửa

Chạy:  python -m tests.chay_thu_sua
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

from lxml import etree

from app.service import kiem_tra_van_ban, sua_van_ban

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
DAM = "\033[1m"
DO = "\033[91m"
XANH = "\033[92m"
RESET = "\033[0m"


def thu_muc_mac_dinh() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    trong_docker = Path("/srv/data/mau-thu")
    if trong_docker.exists():
        return trong_docker
    return Path(__file__).resolve().parents[2] / "data" / "mau-thu"


def dem_dau_vet_thay_doi(duong_dan: Path) -> dict[str, int]:
    """Đếm số dấu vết theo dõi thay đổi trong file, theo từng loại."""
    with zipfile.ZipFile(duong_dan) as z:
        root = etree.fromstring(z.read("word/document.xml"))
    return {
        ten: len(list(root.iter(f"{{{W}}}{ten}")))
        for ten in ("ins", "del", "rPrChange", "pPrChange")
    }


def kiem_tra_mo_lai_duoc(duong_dan: Path) -> str:
    """File Word hợp lệ thì python-docx phải mở và đọc được nội dung."""
    try:
        from docx import Document

        doc = Document(str(duong_dan))
        so_doan = len(doc.paragraphs)
        return f"{XANH}mở lại được, {so_doan} đoạn{RESET}"
    except Exception as e:
        return f"{DO}KHÔNG mở được: {e}{RESET}"


def chay(duong_dan_vao: Path, thu_muc_ra: Path) -> None:
    print()
    print("=" * 78)
    print(f"{DAM}SỬA: {duong_dan_vao.name}{RESET}")
    print("=" * 78)

    truoc = kiem_tra_van_ban(duong_dan_vao)
    tu_sua_truoc = [l for l in truoc.cac_loi if l.tu_sua_duoc]
    sua_tay_truoc = [l for l in truoc.cac_loi if not l.tu_sua_duoc]

    print(
        f"  Trước khi sửa : {truoc.thong_ke.tong_so_loi} lỗi "
        f"({len(tu_sua_truoc)} tự sửa được, {len(sua_tay_truoc)} phải sửa tay)"
    )

    duong_dan_ra = thu_muc_ra / f"{duong_dan_vao.stem} - da-sua.docx"
    kq = sua_van_ban(duong_dan_vao, duong_dan_ra, theo_doi_thay_doi=True)

    print(f"  Số thay đổi   : {kq.so_thay_doi}")
    print(f"  File kết quả  : {kiem_tra_mo_lai_duoc(duong_dan_ra)}")

    dau_vet = dem_dau_vet_thay_doi(duong_dan_ra)
    print(
        f"  Dấu vết Word  : {dau_vet['rPrChange']} thay đổi định dạng chữ, "
        f"{dau_vet['pPrChange']} định dạng đoạn, "
        f"{dau_vet['ins']} chèn, {dau_vet['del']} xóa"
    )

    if kq.da_sua:
        print()
        print(f"  {DAM}Đã sửa tự động:{RESET}")
        for mo_ta in kq.da_sua:
            print(f"    · {mo_ta}")

    # Kiểm tra lại trên file đã sửa
    sau = kiem_tra_van_ban(duong_dan_ra)
    tu_sua_sau = [l for l in sau.cac_loi if l.tu_sua_duoc]
    sua_tay_sau = [l for l in sau.cac_loi if not l.tu_sua_duoc]

    print()
    print(
        f"  {DAM}Kiểm tra lại file đã sửa:{RESET} {sau.thong_ke.tong_so_loi} lỗi "
        f"({len(tu_sua_sau)} tự sửa được, {len(sua_tay_sau)} phải sửa tay)"
    )

    # Kỳ vọng 1: lỗi tự sửa được phải giảm về gần 0
    if tu_sua_sau:
        print(f"  {DO}Còn sót lỗi lẽ ra đã tự sửa:{RESET}")
        for l in tu_sua_sau:
            print(f"    · [{l.ma}] {l.tieu_de}")
    else:
        print(f"  {XANH}✓ Toàn bộ lỗi tự sửa được đã hết{RESET}")

    # Kỳ vọng 2: lỗi cần người quyết định phải còn nguyên
    if len(sua_tay_sau) == len(sua_tay_truoc):
        print(
            f"  {XANH}✓ {len(sua_tay_sau)} lỗi cần người quyết định "
            f"vẫn còn nguyên, máy không tự ý sửa{RESET}"
        )
    else:
        print(
            f"  {DO}✗ Số lỗi phải sửa tay thay đổi: "
            f"{len(sua_tay_truoc)} → {len(sua_tay_sau)}{RESET}"
        )
        for l in sua_tay_sau:
            print(f"    · [{l.ma}] {l.tieu_de}")


if __name__ == "__main__":
    thu_muc = thu_muc_mac_dinh()
    thu_muc_ra = thu_muc / "da-sua"
    thu_muc_ra.mkdir(parents=True, exist_ok=True)

    cac_file = sorted(
        f
        for f in thu_muc.glob("*.docx")
        if "da-sua" not in f.stem
    )
    if not cac_file:
        print(f"Không có file .docx nào trong {thu_muc}")
        sys.exit(1)

    for f in cac_file:
        chay(f, thu_muc_ra)
