"""
Bản ghi một văn bản pháp luật trong kho tham chiếu.

Nguyên tắc bắt buộc, nhắc lại vì nó chi phối toàn bộ thiết kế ở đây:

    Máy KHÔNG được tự kết luận một văn bản còn hay hết hiệu lực.

Mọi kết luận phải truy được về một dữ kiện lấy từ nguồn có thật, kèm đường
dẫn và ngày thu thập. Không tra được thì trả lời "chưa xác định, đề nghị
kiểm tra thủ công" — tuyệt đối không đoán.

Vì vậy mỗi bản ghi luôn mang theo `nguon` và `ngay_thu_thap`. Một bản ghi
không có hai trường đó là dữ liệu không dùng được.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Optional

# Trạng thái hiệu lực. Cố ý có một giá trị "chưa rõ" và đó là mặc định:
# thà nói không biết còn hơn nói sai.
CON_HIEU_LUC = "còn hiệu lực"
HET_HIEU_LUC = "hết hiệu lực"
CHUA_XAC_DINH = "chưa xác định"


@dataclass
class VanBanThamChieu:
    """Một văn bản pháp luật đã thu thập được."""

    so_ky_hieu: str                      # ví dụ "30/2020/NĐ-CP"
    trich_yeu: str = ""
    loai: str = ""                       # Nghị định, Thông tư, Quyết định...
    co_quan_ban_hanh: str = ""
    ngay_ban_hanh: str = ""              # ISO yyyy-mm-dd
    ngay_co_hieu_luc: str = ""
    ngay_het_hieu_luc: str = ""

    # Mặc định là "chưa xác định" chứ KHÔNG phải "còn hiệu lực".
    # Nguồn đang dùng (vanban.chinhphu.vn) không công bố trạng thái hiệu lực,
    # nên suy ra "còn hiệu lực" từ việc văn bản có mặt trong kho là sai.
    trang_thai: str = CHUA_XAC_DINH

    bi_thay_the_boi: list[str] = field(default_factory=list)
    sua_doi_bo_sung_cho: list[str] = field(default_factory=list)

    ma_tren_nguon: str = ""              # docid, để thu thập lại không trùng
    link_chi_tiet: str = ""
    link_tai_ve: str = ""

    # Hai trường bắt buộc — xem docstring đầu file
    nguon: str = ""
    ngay_thu_thap: str = ""

    def thanh_dict(self) -> dict:
        return asdict(self)

    @property
    def khoa(self) -> str:
        """Khóa chuẩn hóa để tra cứu, không phân biệt hoa thường và dấu cách."""
        return chuan_hoa_so_ky_hieu(self.so_ky_hieu)


# ---------------------------------------------------------------------------
# Ký tự nhìn giống hệt chữ Latin nhưng là bảng chữ khác (đồng tự — homoglyph)
#
# KHÔNG PHẢI LO XA. Thu thập 240 nghị định từ chính cổng vanban.chinhphu.vn
# thì 14 văn bản (6%) có ký tự Kirin lẫn trong số ký hiệu:
#
#     "184/2026/NĐ-CР"  — chữ P cuối là У+0420 CYRILLIC CAPITAL LETTER ER
#     "258/2026/NÐ-CP"  — chữ Đ là U+00D0 LATIN CAPITAL LETTER ETH
#
# Trên màn hình hai chuỗi này giống hệt "184/2026/NĐ-CP". Không ai nhìn ra.
# Nhưng máy so chuỗi thì thấy khác hoàn toàn.
#
# Vì sao phải xử lý: công chức hay chép số ký hiệu từ trang mạng vào văn bản
# của mình. Chép nguyên ký tự Kirin sang. Nếu không gộp về Latin, hệ thống sẽ
# báo "không tìm thấy văn bản này" trên một căn cứ hoàn toàn có thật — người
# dùng nhìn màn hình thấy đúng y số mình gõ, và kết luận công cụ hỏng.
#
# Bảng dưới chỉ gồm những chữ cái thực sự xuất hiện trong số ký hiệu và tên
# cơ quan Việt Nam. Cố ý KHÔNG gộp bừa toàn bộ Unicode: gộp rộng quá thì
# tên riêng tiếng nước ngoài trong văn bản sẽ bị bóp méo.
DONG_TU = {
    # Kirin hoa
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
    "Р": "P", "С": "C", "Т": "T", "У": "Y", "Х": "X", "І": "I", "Ј": "J",
    "Ѕ": "S", "Ғ": "F",
    # Kirin thường
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x",
    "і": "i", "ј": "j", "ѕ": "s",
    # Hy Lạp hoa
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K",
    "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
    # Hy Lạp thường
    "ο": "o", "ρ": "p", "ν": "v",
    # Latin mở rộng bị dùng nhầm cho Đ
    "Ð": "Đ",   # U+00D0 ETH — rất hay bị gõ nhầm thành Đ (U+0110)
    "ð": "đ",
    "Ɖ": "Đ",   # U+0189
    # Dấu gạch: gạch dài, gạch ngang, dấu trừ toán học -> gạch nối thường
    "–": "-", "—": "-", "‒": "-", "−": "-", "‐": "-", "‑": "-",
    # Dấu gạch chéo toàn rộng
    "／": "/",
}

_BANG_DOI = str.maketrans(DONG_TU)


def gop_dong_tu(chuoi: str) -> str:
    """Đổi mọi ký tự đồng tự về chữ Latin tương ứng."""
    return chuoi.translate(_BANG_DOI)


def tim_dong_tu(chuoi: str) -> list[tuple[int, str, str]]:
    """
    Tìm các ký tự đồng tự trong chuỗi.

    Trả về [(vị trí, ký tự lạ, tên Unicode)] để báo cáo nói rõ được sai ở
    đâu — báo "có ký tự lạ" mà không chỉ chỗ thì người dùng không sửa nổi,
    vì mắt thường không thấy gì bất thường.
    """
    ket_qua = []
    for vi_tri, ky_tu in enumerate(chuoi):
        if ky_tu in DONG_TU and DONG_TU[ky_tu] != ky_tu:
            try:
                ten = unicodedata.name(ky_tu)
            except ValueError:
                ten = f"U+{ord(ky_tu):04X}"
            ket_qua.append((vi_tri, ky_tu, ten))
    return ket_qua


def chuan_hoa_so_ky_hieu(so: str) -> str:
    """
    Đưa số ký hiệu về một dạng duy nhất để so khớp.

    Cùng một văn bản được người ta viết rất nhiều kiểu:
        "30/2020/NĐ-CP", "30/2020/ND-CP", "Số 30 /2020/NĐ - CP", "30/2020/nđ-cp"

    Hàm này gộp hết về "30/2020/ND-CP". Có bỏ dấu tiếng Việt vì Đ/D là chỗ
    người soạn hay gõ lẫn nhất, và giữ nguyên dấu ở đây chỉ tạo ra tra trượt.
    """
    if not so:
        return ""
    s = unicodedata.normalize("NFC", so).strip()
    s = re.sub(r"^\s*[Ss]ố\s*:?\s*", "", s)          # bỏ tiền tố "Số:"
    s = gop_dong_tu(s)                                 # Kirin/Hy Lạp -> Latin
    s = s.replace("Đ", "D").replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"\s+", "", s)                          # bỏ mọi khoảng trắng
    return s.upper()


# Bảng suy ra loại văn bản từ phần chữ của số ký hiệu.
# Chỉ dùng để điền cho đẹp báo cáo; không dùng để kết luận điều gì.
VIET_TAT_LOAI = {
    "ND-CP": "Nghị định",
    "QD-TTg": "Quyết định của Thủ tướng",
    "QD-UBND": "Quyết định của UBND",
    "NQ-HDND": "Nghị quyết của HĐND",
    "NQ-CP": "Nghị quyết của Chính phủ",
    "TT-BNV": "Thông tư",
    "QH": "Luật / Nghị quyết Quốc hội",
    "PL-UBTVQH": "Pháp lệnh",
    "VBHN": "Văn bản hợp nhất",
}


def doan_loai_van_ban(so_ky_hieu: str) -> str:
    """Đoán tên loại từ số ký hiệu. Không chắc thì trả về chuỗi rỗng."""
    khoa = chuan_hoa_so_ky_hieu(so_ky_hieu)
    for viet_tat, ten in VIET_TAT_LOAI.items():
        if khoa.endswith(chuan_hoa_so_ky_hieu(viet_tat)):
            return ten
    if re.search(r"/TT-", khoa):
        return "Thông tư"
    if re.search(r"/QD-", khoa):
        return "Quyết định"
    if re.search(r"/NQ-", khoa):
        return "Nghị quyết"
    return ""


def ngay_iso(chuoi: str) -> str:
    """
    Đổi ngày kiểu Việt Nam sang ISO. Nhận cả 24/04/2026 và 24-04-2026.
    Không đọc được thì trả chuỗi rỗng — không đoán.
    """
    if not chuoi:
        return ""
    m = re.search(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", chuoi.strip())
    if not m:
        return ""
    ngay, thang, nam = (int(x) for x in m.groups())
    try:
        return date(nam, thang, ngay).isoformat()
    except ValueError:
        return ""


def ngay_tu_ten_tep(ten_tep: str) -> str:
    """
    Lấy ngày ban hành từ tên tệp PDF của cổng Chính phủ.

    Tên tệp có dạng "1477_qd-ttg_04082026-signed.signed.pdf" — cụm 8 chữ số
    là ddmmyyyy. Đây là nguồn dự phòng khi bảng danh sách thiếu ngày.
    """
    for m in re.finditer(r"(?<!\d)(\d{2})(\d{2})(20\d{2})(?!\d)", ten_tep):
        ngay, thang, nam = (int(x) for x in m.groups())
        try:
            return date(nam, thang, ngay).isoformat()
        except ValueError:
            continue
    return ""


def gop_ban_ghi(cu: VanBanThamChieu, moi: VanBanThamChieu) -> VanBanThamChieu:
    """
    Gộp hai bản ghi cùng một văn bản thu được từ hai lần chạy.

    Quy tắc: dữ liệu mới điền vào chỗ trống của bản cũ, nhưng KHÔNG xóa dữ
    liệu đã có bằng chuỗi rỗng. Riêng trạng thái hiệu lực thì bản mới thắng
    nếu nó xác định được — vì hiệu lực là thứ thay đổi theo thời gian.
    """
    ket_qua = VanBanThamChieu(**cu.thanh_dict())
    for ten, gia_tri in moi.thanh_dict().items():
        if not gia_tri:
            continue
        if ten == "trang_thai" and gia_tri == CHUA_XAC_DINH:
            continue
        if isinstance(gia_tri, list):
            hien = list(getattr(ket_qua, ten))
            for x in gia_tri:
                if x not in hien:
                    hien.append(x)
            setattr(ket_qua, ten, hien)
        else:
            setattr(ket_qua, ten, gia_tri)
    return ket_qua
