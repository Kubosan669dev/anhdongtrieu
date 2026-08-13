"""
Thử Nhóm D — căn cứ pháp lý còn thiếu.

Chạy:  python -m tests.chay_thu_can_cu_thieu

Nhóm D là nhóm dễ gây phiền nhất trong cả sáu nhóm. Nó không nói "chỗ này
sai" mà nói "hình như bạn quên cái này" — và nó đoán bằng từ khóa, tức là
đoán mù. Một văn bản đúng mà bị nhắc năm sáu dòng vô nghĩa thì người dùng
tắt luôn nhóm này, kéo theo cả những nhắc nhở đáng giá.

Vì vậy bài thử này nghiêng hẳn về phía chống nhắc bừa:

  PHẦN A — KHÔNG ĐƯỢC NHẮC (nhiều phép thử nhất, và là phần quan trọng nhất)
  PHẦN B — PHẢI NHẮC khi thật sự thiếu
  PHẦN C — các ràng buộc bất biến của nhóm D
  PHẦN D — trên văn bản mẫu thật
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from app.checkers.nhom_d import KiemTraCanCuThieu
from app.docs.components import (
    CAN_CU,
    NOI_DUNG,
    TEN_LOAI,
    TRICH_YEU,
    ThanhPhanNhanDien,
)
from app.rules.loader import nap_bang_can_cu
from app.service import kiem_tra_van_ban

XANH = "\033[92m"
DO = "\033[91m"
DAM = "\033[1m"
MO = "\033[90m"
HET = "\033[0m"


# --- Dựng tài liệu giả -----------------------------------------------------
# Nhóm D chỉ đọc chữ và nhãn thành phần, không đụng tới định dạng, nên dựng
# thẳng đối tượng là đủ — nhanh hơn hẳn so với sinh file .docx thật.


@dataclass
class _Doan:
    chi_so: int
    van_ban: str
    la_dong_trong: bool = False


@dataclass
class _TaiLieuGia:
    cac_doan: list = field(default_factory=list)

    @property
    def toan_van(self) -> str:
        return "\n".join(d.van_ban for d in self.cac_doan)


def _chay_tren(cac_muc: list[tuple[str, str]]):
    """cac_muc: danh sách (mã thành phần, nội dung đoạn)."""
    tai_lieu = _TaiLieuGia(
        cac_doan=[_Doan(i, van) for i, (_, van) in enumerate(cac_muc)]
    )
    thanh_phan = {
        i: ThanhPhanNhanDien(i, ma, 1.0) for i, (ma, _) in enumerate(cac_muc)
    }
    return KiemTraCanCuThieu(tai_lieu, thanh_phan, nap_bang_can_cu()).chay()


def bao_dat(dieu_kien: bool, mo_ta: str) -> bool:
    print(f"  {XANH}✓{HET} {mo_ta}" if dieu_kien else f"  {DO}✗{HET} {mo_ta}")
    return dieu_kien


def _in_bao_nham(cac_loi) -> None:
    for l in cac_loi:
        print(f"      {DO}nhắc thừa:{HET} [{l.muc_do.value}] {l.tieu_de}")


# --- Các mảnh dùng lại ------------------------------------------------------

CAN_CU_THAM_QUYEN = (
    CAN_CU,
    "Căn cứ Luật Tổ chức chính quyền địa phương ngày 19 tháng 02 năm 2025;",
)
DONG_DE_NGHI = (
    NOI_DUNG,
    "Theo đề nghị của công chức Văn phòng - Thống kê Ủy ban nhân dân phường.",
)


def main() -> int:
    dat = True
    bang = nap_bang_can_cu()

    print("=" * 78)
    print(f"{DAM}CĂN CỨ PHÁP LÝ CÒN THIẾU{HET}")
    print("=" * 78)
    print(f"  Quy tắc theo loại văn bản : {len(bang.get('theo_loai_van_ban', []))}")
    print(f"  Lĩnh vực trong bảng gợi ý : {len(bang.get('linh_vuc', []))}")
    print(f"  Nhắc tối đa mỗi văn bản   : "
          f"{bang.get('thong_tin', {}).get('so_goi_y_toi_da')} dòng")
    if not bang.get("thong_tin", {}).get("da_kiem_chung"):
        print(f"  {MO}(bảng lĩnh vực CHƯA được văn thư xác nhận — "
              f"mọi gợi ý báo ở mức nhắc nhở){HET}")
    print()

    # ======================================================================
    print(f"{DAM}PHẦN A — không được nhắc{HET}")

    # 1. Báo cáo vốn không dùng chuỗi căn cứ. Nhắc nó thiếu Luật Đất đai là
    #    kiểu báo sai ngớ ngẩn nhất mà nhóm này có thể mắc.
    loi = _chay_tren([
        (TEN_LOAI, "BÁO CÁO"),
        (TRICH_YEU, "Kết quả công tác quản lý đất đai quý II năm 2026"),
        (NOI_DUNG, "Trong quý II, phường đã tiếp nhận 42 hồ sơ về quyền sử "
                   "dụng đất, hoàn thành đo đạc 15 thửa đất."),
    ])
    d = bao_dat(len(loi) == 0, "Báo cáo không có phần căn cứ — im lặng hoàn toàn")
    if not d:
        _in_bao_nham(loi)
    dat &= d

    # 2. Quyết định đầy đủ thẩm quyền và dòng đề nghị
    loi = _chay_tren([
        (TEN_LOAI, "QUYẾT ĐỊNH"),
        (TRICH_YEU, "Về việc thành lập Tổ công tác rà soát hộ nghèo"),
        CAN_CU_THAM_QUYEN,
        (CAN_CU, "Căn cứ Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 "
                 "của Chính phủ về công tác văn thư;"),
        DONG_DE_NGHI,
    ])
    ma = {l.ma for l in loi}
    d = bao_dat(
        "D.thieu_tham_quyen" not in ma and "D.thieu_de_nghi" not in ma,
        "Quyết định đủ thẩm quyền và dòng đề nghị — không nhắc thiếu",
    )
    if not d:
        _in_bao_nham(loi)
    dat &= d

    # 3. Nhắc thoáng qua một từ khóa thì chưa đủ để kết luận thuộc lĩnh vực.
    #    Đây là chốt chặn quan trọng nhất chống nhắc bừa.
    loi = _chay_tren([
        (TEN_LOAI, "TỜ TRÌNH"),
        (TRICH_YEU, "Về việc xin kinh phí sửa chữa trụ sở"),
        CAN_CU_THAM_QUYEN,
        (NOI_DUNG, "Trụ sở nằm trên thửa đất số 120, tờ bản đồ số 3."),
    ])
    d = bao_dat(
        not any(l.ma == "D.goi_y_can_cu_linh_vuc" for l in loi),
        "Một từ khóa lẻ trong nội dung — chưa đủ để nhắc về lĩnh vực",
    )
    if not d:
        _in_bao_nham(loi)
    dat &= d

    # 4. Đã viện dẫn rồi thì không nhắc nữa
    loi = _chay_tren([
        (TEN_LOAI, "QUYẾT ĐỊNH"),
        (TRICH_YEU, "Về việc đăng ký khai sinh cho trẻ em"),
        CAN_CU_THAM_QUYEN,
        (CAN_CU, "Căn cứ Luật Hộ tịch ngày 20 tháng 11 năm 2014;"),
        (CAN_CU, "Căn cứ Nghị định số 123/2015/NĐ-CP ngày 15 tháng 11 năm 2015 "
                 "của Chính phủ quy định chi tiết một số điều của Luật Hộ tịch;"),
        (NOI_DUNG, "Đăng ký khai sinh, cấp trích lục khai sinh theo quy định."),
        DONG_DE_NGHI,
    ])
    d = bao_dat(
        not any(l.ma == "D.goi_y_can_cu_linh_vuc" for l in loi),
        "Đã viện dẫn đủ căn cứ của lĩnh vực — không nhắc lại",
    )
    if not d:
        _in_bao_nham(loi)
    dat &= d

    # 5. Trần số lượng gợi ý. Văn bản chạm nhiều lĩnh vực cùng lúc vẫn không
    #    được biến báo cáo thành một danh sách dài vô dụng.
    loi = _chay_tren([
        (TEN_LOAI, "QUYẾT ĐỊNH"),
        (TRICH_YEU, "Về việc xử phạt vi phạm hành chính trong lĩnh vực đất đai "
                    "và trật tự xây dựng"),
        CAN_CU_THAM_QUYEN,
        (NOI_DUNG, "Hành vi xây dựng không phép trên thửa đất đã được cấp giấy "
                   "chứng nhận quyền sử dụng đất; lập biên bản vi phạm và áp "
                   "dụng biện pháp khắc phục hậu quả; đối tượng đã đăng ký "
                   "thường trú tại phường; xét khen thưởng tổ công tác."),
        DONG_DE_NGHI,
    ])
    so_goi_y = sum(1 for l in loi if l.ma == "D.goi_y_can_cu_linh_vuc")
    tran = int(bang.get("thong_tin", {}).get("so_goi_y_toi_da", 3))
    d = bao_dat(
        so_goi_y <= tran,
        f"Văn bản chạm nhiều lĩnh vực — nhắc {so_goi_y} dòng, không vượt trần {tran}",
    )
    dat &= d

    # 6. Kế hoạch không bắt buộc có căn cứ
    loi = _chay_tren([
        (TEN_LOAI, "KẾ HOẠCH"),
        (TRICH_YEU, "Tổ chức Ngày hội Đại đoàn kết toàn dân tộc"),
        (NOI_DUNG, "Thời gian: tháng 11 năm 2026. Địa điểm: nhà văn hóa khu phố."),
    ])
    d = bao_dat(
        not any(l.ma == "D.khong_co_phan_can_cu" for l in loi),
        "Kế hoạch không có phần căn cứ — không coi là sai cấu trúc",
    )
    if not d:
        _in_bao_nham(loi)
    dat &= d
    print()

    # ======================================================================
    print(f"{DAM}PHẦN B — phải nhắc khi thật sự thiếu{HET}")

    # 1. Quyết định không có dòng căn cứ nào
    loi = _chay_tren([
        (TEN_LOAI, "QUYẾT ĐỊNH"),
        (TRICH_YEU, "Về việc kiện toàn Ban Chỉ đạo phòng chống thiên tai"),
        (NOI_DUNG, "Điều 1. Kiện toàn Ban Chỉ đạo gồm các ông, bà có tên sau."),
    ])
    loi_cau_truc = [l for l in loi if l.ma == "D.khong_co_phan_can_cu"]
    dat &= bao_dat(
        len(loi_cau_truc) == 1, "Bắt được Quyết định không có phần căn cứ"
    )
    dat &= bao_dat(
        bool(loi_cau_truc) and loi_cau_truc[0].muc_do.value == "nghiêm trọng",
        "Quyết định thiếu hẳn phần căn cứ — xếp mức nghiêm trọng",
    )

    # 2. Thiếu căn cứ thẩm quyền
    loi = _chay_tren([
        (TEN_LOAI, "QUYẾT ĐỊNH"),
        (TRICH_YEU, "Về việc thành lập Tổ bảo vệ an ninh trật tự"),
        (CAN_CU, "Căn cứ Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 "
                 "của Chính phủ về công tác văn thư;"),
        DONG_DE_NGHI,
    ])
    dat &= bao_dat(
        any(l.ma == "D.thieu_tham_quyen" for l in loi),
        "Bắt được Quyết định thiếu căn cứ về thẩm quyền",
    )

    # 3. Thiếu dòng đề nghị
    loi = _chay_tren([
        (TEN_LOAI, "QUYẾT ĐỊNH"),
        (TRICH_YEU, "Về việc thành lập Tổ bảo vệ an ninh trật tự"),
        CAN_CU_THAM_QUYEN,
        (NOI_DUNG, "Điều 1. Thành lập Tổ bảo vệ an ninh trật tự khu phố 5."),
    ])
    dat &= bao_dat(
        any(l.ma == "D.thieu_de_nghi" for l in loi),
        "Bắt được Quyết định thiếu dòng “Theo đề nghị của”",
    )

    # 4. Đủ từ khóa lĩnh vực nhưng chưa viện dẫn luật gốc
    loi = _chay_tren([
        (TEN_LOAI, "QUYẾT ĐỊNH"),
        (TRICH_YEU, "Về việc thu hồi đất để xây dựng nhà văn hóa khu phố"),
        CAN_CU_THAM_QUYEN,
        (NOI_DUNG, "Thu hồi 250 m2 thuộc thửa đất số 45; thực hiện bồi thường "
                   "giải phóng mặt bằng theo phương án đã duyệt."),
        DONG_DE_NGHI,
    ])
    goi_y = [l for l in loi if l.ma == "D.goi_y_can_cu_linh_vuc"]
    dat &= bao_dat(
        len(goi_y) >= 1, "Nhắc bổ sung căn cứ về đất đai khi chưa viện dẫn"
    )
    dat &= bao_dat(
        bool(goi_y) and "Luật Đất đai" in (goi_y[0].gia_tri_yeu_cau or ""),
        "Nói rõ văn bản nào còn thiếu, không nói chung chung",
    )
    print()

    # ======================================================================
    print(f"{DAM}PHẦN C — ràng buộc bất biến của nhóm D{HET}")

    tat_ca_loi = []
    for bo in (
        [(TEN_LOAI, "QUYẾT ĐỊNH"), (TRICH_YEU, "Về việc thu hồi đất"),
         (NOI_DUNG, "Thu hồi thửa đất số 45.")],
        [(TEN_LOAI, "QUYẾT ĐỊNH"),
         (TRICH_YEU, "Về việc giải quyết khiếu nại của công dân"),
         CAN_CU_THAM_QUYEN,
         (NOI_DUNG, "Thụ lý đơn khiếu nại, tổ chức đối thoại với người khiếu nại.")],
    ):
        tat_ca_loi += _chay_tren(bo)

    dat &= bao_dat(
        all(not l.tu_sua_duoc for l in tat_ca_loi),
        "KHÔNG lỗi nào tự sửa được — thêm căn cứ pháp lý là việc của người",
    )
    dat &= bao_dat(
        all(l.can_cu_quy_dinh.strip() for l in tat_ca_loi),
        "Mọi lỗi đều dẫn được căn cứ",
    )
    goi_y = [l for l in tat_ca_loi if l.ma == "D.goi_y_can_cu_linh_vuc"]
    dat &= bao_dat(
        all(l.muc_do.value == "nhắc nhở" for l in goi_y),
        "Gợi ý theo lĩnh vực chỉ ở mức nhắc nhở, không bao giờ cao hơn",
    )
    dat &= bao_dat(
        all(l.can_nguoi_xac_nhan for l in goi_y),
        "Gợi ý theo lĩnh vực luôn kèm cờ cần người xác nhận",
    )
    dat &= bao_dat(
        all("chưa xác nhận" in l.can_cu_quy_dinh.lower() for l in goi_y),
        "Nói thẳng trong căn cứ rằng dữ liệu chưa được văn thư xác nhận",
    )
    print()

    # ======================================================================
    print(f"{DAM}PHẦN D — trên văn bản mẫu thật{HET}")
    thu_muc = (
        Path(os.environ["TROLYVB_THU_MUC_DU_LIEU"]) / "mau-thu"
        if os.environ.get("TROLYVB_THU_MUC_DU_LIEU")
        else Path("/srv/data/mau-thu")
    )
    if (thu_muc / "to-trinh-dung.docx").exists():
        bc = kiem_tra_van_ban(thu_muc / "to-trinh-dung.docx")
        loi_d = [l for l in bc.cac_loi if l.nhom.value == "D"]
        d = bao_dat(
            len(loi_d) == 0,
            f"to-trinh-dung.docx: không bị nhắc gì ở Nhóm D (được {len(loi_d)})",
        )
        if not d:
            _in_bao_nham(loi_d)
        dat &= d
    else:
        print(f"  {MO}bỏ qua — chưa có file mẫu ở {thu_muc}{HET}")
    print()

    print("=" * 78)
    if dat:
        print(f"{XANH}✓ Toàn bộ phép thử căn cứ còn thiếu đều đạt.{HET}")
        return 0
    print(f"{DO}✗ Có phép thử không đạt — xem các dòng ✗ ở trên.{HET}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
