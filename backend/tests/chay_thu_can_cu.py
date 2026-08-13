"""
Thử Nhóm C — đối soát căn cứ pháp lý.

Chạy:  python -m tests.chay_thu_can_cu

Nhóm C là nhóm dễ gây hại nhất nếu báo sai: nó nói với công chức rằng một
căn cứ pháp lý của họ có vấn đề. Báo nhầm ở đây khiến người ta sửa một dòng
vốn đang đúng — tệ hơn nhiều so với việc bỏ sót.

Vì vậy bài thử chia làm hai nửa, và **nửa chống báo nhầm quan trọng hơn**:

  PHẦN A — KHÔNG ĐƯỢC BÁO trên các căn cứ hợp lệ
  PHẦN B — PHẢI BÁO trên các căn cứ thật sự có vấn đề
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from app.checkers.nhom_c import DoiSoatCanCu
from app.docs.components import CAN_CU, ThanhPhanNhanDien
from app.kho.tra_cuu import boc_trich_dan, loai_khop_ky_hieu, nap_kho
from app.rules.loader import nap_danh_muc_hieu_luc
from app.service import kiem_tra_van_ban

XANH = "\033[92m"
DO = "\033[91m"
DAM = "\033[1m"
MO = "\033[90m"
HET = "\033[0m"


# --- Dựng tài liệu giả chỉ gồm các dòng căn cứ -----------------------------
# Không cần file .docx thật: Nhóm C chỉ đọc chữ của các đoạn được gán nhãn
# căn cứ, nên dựng thẳng đối tượng là đủ và chạy nhanh hơn nhiều.


@dataclass
class _Doan:
    chi_so: int
    van_ban: str
    la_dong_trong: bool = False


@dataclass
class _TaiLieuGia:
    cac_doan: list


def _chay_tren(cac_dong: list[str]):
    tai_lieu = _TaiLieuGia(
        cac_doan=[_Doan(i, d) for i, d in enumerate(cac_dong)]
    )
    thanh_phan = {
        i: ThanhPhanNhanDien(i, CAN_CU, 1.0) for i in range(len(cac_dong))
    }
    return DoiSoatCanCu(tai_lieu, thanh_phan).chay()


def bao_dat(dieu_kien: bool, mo_ta: str) -> bool:
    print(f"  {XANH}✓{HET} {mo_ta}" if dieu_kien else f"  {DO}✗{HET} {mo_ta}")
    return dieu_kien


def main() -> int:
    tat_ca_dat = True
    kho = nap_kho()
    dm = nap_danh_muc_hieu_luc()

    print("=" * 78)
    print(f"{DAM}ĐỐI SOÁT CĂN CỨ PHÁP LÝ{HET}")
    print("=" * 78)
    print(f"  Kho văn bản      : {kho.so_ban_ghi} bản ghi, "
          f"{kho.ngay_som_nhat} → {kho.ngay_muon_nhat}")
    print(f"  Loại kho đang có : {len(kho.cac_loai_co_trong_kho)} loại")
    print(f"  Danh mục hết hiệu lực: {len(dm.get('danh_muc', []))} văn bản")
    chua_kiem = [m for m in dm.get("danh_muc", []) if not m.get("da_kiem_chung")]
    if chua_kiem:
        print(f"  {MO}({len(chua_kiem)} mục văn thư chưa xác nhận — "
              f"hệ thống báo ở mức thấp hơn){HET}")
    print()

    # ======================================================================
    print(f"{DAM}PHẦN A — không được báo trên căn cứ hợp lệ{HET}")

    hop_le = [
        ("Nghị định còn hiệu lực",
         "Căn cứ Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 của "
         "Chính phủ về công tác văn thư;"),
        ("Luật không ghi số ký hiệu",
         "Căn cứ Luật Tổ chức chính quyền địa phương ngày 19 tháng 02 năm 2025;"),
        ("Quyết định của UBND tỉnh — kho không có loại này",
         "Căn cứ Quyết định số 15/2026/QĐ-UBND ngày 20 tháng 01 năm 2026 của "
         "Ủy ban nhân dân tỉnh Quảng Ninh về phân cấp quản lý ngân sách;"),
        ("Dòng căn cứ không có số ký hiệu",
         "Căn cứ ý kiến của Phòng Nội vụ tại cuộc họp ngày 20 tháng 5 năm 2026;"),
        ("Văn bản cũ nhưng còn hiệu lực, ngoài khoảng kho phủ",
         "Căn cứ Nghị định số 99/2016/NĐ-CP ngày 01 tháng 7 năm 2016 của "
         "Chính phủ về quản lý và sử dụng con dấu;"),
    ]
    for ten, dong in hop_le:
        loi = _chay_tren([dong])
        dat = bao_dat(len(loi) == 0, f"{ten}")
        if not dat:
            for l in loi:
                print(f"      {DO}báo nhầm:{HET} [{l.muc_do.value}] {l.tieu_de}")
        tat_ca_dat &= dat
    print()

    # ======================================================================
    print(f"{DAM}PHẦN B — phải báo trên căn cứ có vấn đề{HET}")

    # 1. Căn cứ đã hết hiệu lực, đứng một mình
    loi = _chay_tren([
        "Căn cứ Thông tư số 01/2011/TT-BNV ngày 19 tháng 01 năm 2011 của "
        "Bộ Nội vụ hướng dẫn thể thức và kỹ thuật trình bày văn bản hành chính;"
    ])
    ma = {l.ma for l in loi}
    tat_ca_dat &= bao_dat(
        "C.can_cu_het_hieu_luc" in ma, "Bắt được căn cứ đã hết hiệu lực"
    )
    tat_ca_dat &= bao_dat(
        all(not l.tu_sua_duoc for l in loi),
        "KHÔNG tự sửa căn cứ pháp lý — thay căn cứ là việc của người",
    )

    # 2. Viện dẫn cả bản cũ lẫn bản thay thế nó
    loi = _chay_tren([
        "Căn cứ Thông tư số 01/2011/TT-BNV ngày 19 tháng 01 năm 2011 của Bộ Nội vụ;",
        "Căn cứ Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 của Chính phủ;",
    ])
    ma = {l.ma for l in loi}
    tat_ca_dat &= bao_dat(
        "C.can_cu_mau_thuan" in ma, "Bắt được việc viện dẫn cả bản cũ lẫn bản mới"
    )
    tat_ca_dat &= bao_dat(
        "C.can_cu_het_hieu_luc" not in ma,
        "KHÔNG báo chồng hai lỗi trên cùng một dòng căn cứ",
    )

    # 3. Tên loại lệch số ký hiệu
    loi = _chay_tren([
        "Căn cứ Nghị định số 01/2026/TT-BNV ngày 19 tháng 01 năm 2026;"
    ])
    tat_ca_dat &= bao_dat(
        any(l.ma == "C.loai_lech_ky_hieu" for l in loi),
        "Bắt được tên loại không khớp số ký hiệu",
    )

    # 4. Mọi lỗi đều dẫn được căn cứ quy định
    tat_ca_dat &= bao_dat(
        all(l.can_cu_quy_dinh.strip() for l in loi),
        "Mọi lỗi Nhóm C đều kèm căn cứ quy định",
    )
    print()

    # ======================================================================
    print(f"{DAM}PHẦN C — trên văn bản mẫu thật{HET}")
    thu_muc = (
        Path(os.environ["TROLYVB_THU_MUC_DU_LIEU"]) / "mau-thu"
        if os.environ.get("TROLYVB_THU_MUC_DU_LIEU")
        else Path("/srv/data/mau-thu")
    )
    if (thu_muc / "to-trinh-dung.docx").exists():
        bc = kiem_tra_van_ban(thu_muc / "to-trinh-dung.docx")
        loi_c = [l for l in bc.cac_loi if l.nhom.value == "C"]
        tat_ca_dat &= bao_dat(
            len(loi_c) == 0,
            f"to-trinh-dung.docx: không có lỗi Nhóm C (được {len(loi_c)})",
        )

        bc = kiem_tra_van_ban(thu_muc / "to-trinh-sai.docx")
        loi_c = [l for l in bc.cac_loi if l.nhom.value == "C"]
        tat_ca_dat &= bao_dat(
            len(loi_c) >= 1,
            f"to-trinh-sai.docx: có bắt lỗi Nhóm C ({len(loi_c)} lỗi)",
        )
    print()

    print("=" * 78)
    if tat_ca_dat:
        print(f"{XANH}✓ Toàn bộ phép thử đối soát căn cứ đều đạt.{HET}")
        return 0
    print(f"{DO}✗ Có phép thử không đạt — xem các dòng ✗ ở trên.{HET}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
