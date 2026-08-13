"""
Xử lý âm tiết tiếng Việt — nền cho việc kiểm tra chính tả.

Vì sao không dùng từ điển tra thẳng: từ điển tiếng Việt mã nguồn mở có chất
lượng không đều, và một từ đúng nhưng không có trong từ điển sẽ bị báo sai.
Tiếng Việt lại có một đặc điểm rất thuận lợi: **mỗi âm tiết viết rời, và cấu
trúc âm tiết là hữu hạn, có quy tắc**. Một âm tiết hợp lệ luôn có dạng:

    (âm đầu)(vần)  +  thanh điệu

Số vần trong tiếng Việt khoảng 160, số âm đầu khoảng 27 — đều liệt kê được.
Cách này bắt được các lỗi gõ thật sự ("nguyeen", "trìnhh", "khng", "vaăn")
mà không cần từ điển, và gần như không báo nhầm.

Điều nó KHÔNG bắt được: âm tiết hợp lệ nhưng sai trong ngữ cảnh — "đinh" là
một từ có thật (cái đinh) nên "quy đinh" không bị bắt ở tầng này. Loại lỗi đó
xử lý bằng danh sách cụm từ hay sai ở file cấu hình.

Hướng an toàn được chọn: bảng vần để **rộng**. Thừa một vần chỉ làm bỏ sót một
ít lỗi; thiếu một vần làm báo nhầm mọi từ dùng vần đó — tệ hơn nhiều.
"""

from __future__ import annotations

import functools
import re
import unicodedata

# Dấu thanh trong Unicode tổ hợp. Chỉ bỏ 5 dấu thanh này,
# GIỮ NGUYÊN dấu phụ tạo chữ cái riêng: ă (breve), â ê ô (circumflex),
# ơ ư (horn) — đó là chữ cái khác chứ không phải thanh điệu.
DAU_THANH = {
    "̀": "huyền",
    "́": "sắc",
    "̃": "ngã",
    "̉": "hỏi",
    "̣": "nặng",
}

# Phụ âm cuối tắc: âm tiết kết thúc bằng các âm này CHỈ mang được
# thanh sắc hoặc thanh nặng. Đây là quy tắc chắc chắn của tiếng Việt.
AM_CUOI_TAC = ("p", "t", "c", "ch")
THANH_CHO_PHEP_SAU_AM_TAC = {"sắc", "nặng"}

MAU_CHI_CHU_CAI = re.compile(r"^[^\W\d_]+$", re.UNICODE)


def tach_thanh_dieu(am_tiet: str) -> tuple[str, str]:
    """
    Trả về (âm tiết không thanh, tên thanh điệu).

    Ví dụ: "trường" -> ("trương", "huyền"); "đã" -> ("đa", "ngã")
    """
    phan_ra = unicodedata.normalize("NFD", am_tiet)
    thanh = "ngang"
    giu_lai = []
    for ky_tu in phan_ra:
        if ky_tu in DAU_THANH:
            thanh = DAU_THANH[ky_tu]
        else:
            giu_lai.append(ky_tu)
    return unicodedata.normalize("NFC", "".join(giu_lai)), thanh


def bo_dau_hoan_toan(chuoi: str) -> str:
    """Bỏ mọi dấu, kể cả dấu tạo chữ cái: 'trường' -> 'truong'."""
    chuoi = chuoi.replace("đ", "d").replace("Đ", "D")
    phan_ra = unicodedata.normalize("NFD", chuoi)
    return "".join(
        c for c in phan_ra if unicodedata.category(c) != "Mn"
    )


def co_dau_tieng_viet(chuoi: str) -> bool:
    """True nếu chuỗi có ít nhất một chữ cái mang dấu tiếng Việt."""
    return bo_dau_hoan_toan(chuoi) != chuoi


class BoKiemAmTiet:
    """
    Kiểm tra một âm tiết có đúng cấu trúc tiếng Việt hay không.

    Nhận bảng âm đầu và bảng vần từ file cấu hình, để sửa được mà không
    phải đụng mã nguồn.
    """

    def __init__(self, cac_am_dau: list[str], cac_van: list[str]):
        # Sắp xếp âm đầu dài trước để khớp "ngh" trước "ng", "ng" trước "n"
        self.cac_am_dau = sorted(
            (a.lower() for a in cac_am_dau), key=len, reverse=True
        )
        self.cac_van = {v.lower() for v in cac_van}

    @functools.lru_cache(maxsize=20000)
    def hop_le(self, am_tiet: str) -> bool:
        return self._hop_le(am_tiet)

    def _hop_le(self, am_tiet: str) -> bool:
        am_tiet = am_tiet.strip().lower()
        if not am_tiet or not MAU_CHI_CHU_CAI.match(am_tiet):
            return True  # không phải chữ thuần thì không xét ở đây

        khong_thanh, thanh = tach_thanh_dieu(am_tiet)
        khong_thanh = khong_thanh.lower()

        for am_dau in self.cac_am_dau:
            if not khong_thanh.startswith(am_dau):
                continue
            van = khong_thanh[len(am_dau) :]
            if van in self.cac_van and self._thanh_hop_le(van, thanh):
                return True

        # Âm tiết không có âm đầu, ví dụ "an", "ăn", "uống"
        return khong_thanh in self.cac_van and self._thanh_hop_le(
            khong_thanh, thanh
        )

    @staticmethod
    def _thanh_hop_le(van: str, thanh: str) -> bool:
        """
        Vần kết thúc bằng phụ âm tắc chỉ mang được thanh sắc hoặc nặng.
        Nhờ quy tắc này mà bắt được lỗi kiểu "khàc", "quyèt".
        """
        if van.endswith(AM_CUOI_TAC):
            return thanh in THANH_CHO_PHEP_SAU_AM_TAC
        return True


def tach_am_tiet(van_ban: str) -> list[tuple[str, int]]:
    """
    Tách văn bản thành các âm tiết kèm vị trí ký tự.

    Chỉ lấy các cụm chữ cái thuần — bỏ qua số, dấu câu, ký hiệu.
    """
    return [
        (khop.group(0), khop.start())
        for khop in re.finditer(r"[^\W\d_]+", van_ban, re.UNICODE)
    ]
