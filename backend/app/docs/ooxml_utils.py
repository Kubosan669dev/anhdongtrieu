"""
Tiện ích thao tác XML bên trong file Word.

Điểm phải cẩn thận: OOXML quy định **thứ tự bắt buộc** cho các thẻ con bên
trong w:rPr và w:pPr. Chèn sai thứ tự thì Word báo file hỏng và từ chối mở.
Vì vậy mọi thao tác thêm thẻ đều đi qua `dat_the_theo_thu_tu`.

Danh sách thứ tự dưới đây lấy theo lược đồ CT_RPr và CT_PPr của chuẩn
ECMA-376. Chỉ liệt kê tới những thẻ hệ thống có dùng, phần đuôi giữ nguyên
để thẻ theo dõi thay đổi luôn nằm cuối.
"""

from __future__ import annotations

import copy

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}


def q(ten: str) -> str:
    return f"{{{W}}}{ten}"


# Các thẻ bọc quanh w:r mà nội dung bên trong VẪN thuộc về văn bản hiện tại.
# Bỏ sót nhóm này là mất chữ khi đọc — lỗi rất dễ xảy ra vì w:r thường
# được tìm bằng findall trên w:p, mà findall chỉ lấy con trực tiếp.
THE_BOC_RUN = {
    "ins",          # chữ được chèn thêm ở chế độ theo dõi thay đổi
    "hyperlink",    # siêu liên kết — rất hay gặp trong văn bản thật
    "smartTag",
    "sdt",
    "sdtContent",
    "fldSimple",    # trường tự động, ví dụ số trang
    "moveTo",       # chữ được chuyển tới vị trí này
    "bdo",
    "dir",
}

# Thẻ mà nội dung bên trong KHÔNG còn thuộc văn bản hiện tại
THE_BO_QUA = {
    "del",          # chữ đã bị xóa ở chế độ theo dõi thay đổi
    "moveFrom",     # chữ đã được chuyển đi nơi khác
    "pPr",
    "rPr",
}


def cac_run_trong_doan(doan):
    """
    Lấy toàn bộ w:r của một đoạn văn, theo đúng thứ tự trong tài liệu.

    Xử lý ba trường hợp mà cách tìm con trực tiếp bỏ sót:

      1. Chữ nằm trong w:ins  — văn bản đã bật theo dõi thay đổi. Đây là
         nội dung HIỆN TẠI nên phải đọc.
      2. Chữ nằm trong w:del  — đã bị xóa, KHÔNG đọc.
      3. Chữ nằm trong w:hyperlink — siêu liên kết, rất phổ biến.

    Bỏ sót các trường hợp này thì đoạn văn đọc ra bị thiếu chữ, kéo theo
    báo nhầm hàng loạt: thiếu chữ tạo ra khoảng trắng đôi và chữ thường
    ngay sau dấu chấm.
    """
    for con in doan:
        ten = etree.QName(con).localname
        if ten == "r":
            yield con
        elif ten in THE_BO_QUA:
            continue
        elif ten in THE_BOC_RUN:
            yield from cac_run_trong_doan(con)


# Thứ tự thẻ con trong w:rPr
THU_TU_RPR = [
    "rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps",
    "strike", "dstrike", "outline", "shadow", "emboss", "imprint",
    "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing",
    "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect",
    "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang",
    "eastAsianLayout", "specVanish", "oMath", "rPrChange",
]

# Thứ tự thẻ con trong w:pPr
THU_TU_PPR = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
    "widowControl", "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs",
    "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct",
    "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
    "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents",
    "suppressOverlap", "jc", "textDirection", "textAlignment",
    "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr",
    "pPrChange",
]


def dat_the_theo_thu_tu(cha, ten_the: str, thu_tu: list[str]):
    """
    Lấy thẻ con theo tên, chưa có thì tạo mới và chèn vào ĐÚNG vị trí
    mà lược đồ OOXML quy định.
    """
    hien_co = cha.find(q(ten_the))
    if hien_co is not None:
        return hien_co

    the_moi = etree.SubElement(cha, q(ten_the))
    if ten_the not in thu_tu:
        return the_moi

    vi_tri_can = thu_tu.index(ten_the)
    for con in cha:
        ten_con = etree.QName(con).localname
        if ten_con not in thu_tu:
            continue
        if thu_tu.index(ten_con) > vi_tri_can:
            con.addprevious(the_moi)
            break
    return the_moi


def lay_hoac_tao_rpr(run):
    """w:rPr phải là thẻ con ĐẦU TIÊN của w:r."""
    rpr = run.find(q("rPr"))
    if rpr is None:
        rpr = etree.Element(q("rPr"))
        run.insert(0, rpr)
    return rpr


def lay_hoac_tao_ppr(doan):
    """w:pPr phải là thẻ con ĐẦU TIÊN của w:p."""
    ppr = doan.find(q("pPr"))
    if ppr is None:
        ppr = etree.Element(q("pPr"))
        doan.insert(0, ppr)
    return ppr


def dat_the_rpr(rpr, ten_the: str):
    return dat_the_theo_thu_tu(rpr, ten_the, THU_TU_RPR)


def dat_the_ppr(ppr, ten_the: str):
    return dat_the_theo_thu_tu(ppr, ten_the, THU_TU_PPR)


def dat_cong_tac(rpr, ten_the: str, bat: bool) -> None:
    """
    Đặt thuộc tính kiểu bật/tắt (w:b, w:i).

    Luôn ghi w:val rõ ràng thay vì xóa thẻ khi tắt. Lý do: xóa thẻ nghĩa là
    "không khai báo", và giá trị sẽ rơi về kiểu dáng kế thừa — có thể vẫn đậm.
    Ghi val="0" mới thực sự tắt.
    """
    the = dat_the_rpr(rpr, ten_the)
    the.set(q("val"), "1" if bat else "0")


class BoDemThayDoi:
    """
    Sinh mã số cho các dấu vết theo dõi thay đổi.

    Mỗi thẻ w:ins, w:del, w:rPrChange, w:pPrChange cần một w:id duy nhất
    trong toàn tài liệu, nếu trùng thì Word hiển thị sai.
    """

    def __init__(self, bat_dau: int = 1000):
        self._so = bat_dau

    def tiep(self) -> str:
        self._so += 1
        return str(self._so)


def ghi_dau_vet_rpr(
    rpr,
    rpr_cu_ban_sao,
    tac_gia: str,
    thoi_diem: str,
    bo_dem: BoDemThayDoi,
) -> None:
    """
    Gắn w:rPrChange để Word hiển thị đây là thay đổi định dạng có theo dõi.

    Quy ước OOXML hơi ngược trực giác: thẻ w:rPr ở ngoài mang định dạng MỚI,
    còn bản sao định dạng CŨ nằm bên trong w:rPrChange.
    """
    cu = rpr.find(q("rPrChange"))
    if cu is not None:
        return  # đã gắn rồi, không gắn chồng

    thay_doi = etree.SubElement(rpr, q("rPrChange"))
    thay_doi.set(q("id"), bo_dem.tiep())
    thay_doi.set(q("author"), tac_gia)
    thay_doi.set(q("date"), thoi_diem)
    thay_doi.append(rpr_cu_ban_sao)

    # rPrChange bắt buộc nằm cuối cùng
    rpr.remove(thay_doi)
    rpr.append(thay_doi)


def ghi_dau_vet_ppr(
    ppr,
    ppr_cu_ban_sao,
    tac_gia: str,
    thoi_diem: str,
    bo_dem: BoDemThayDoi,
) -> None:
    """Tương tự cho thay đổi ở mức đoạn văn."""
    if ppr.find(q("pPrChange")) is not None:
        return

    thay_doi = etree.SubElement(ppr, q("pPrChange"))
    thay_doi.set(q("id"), bo_dem.tiep())
    thay_doi.set(q("author"), tac_gia)
    thay_doi.set(q("date"), thoi_diem)

    # pPrChange chứa một w:pPr rút gọn, không được chứa rPr hay sectPr
    ppr_trong = etree.SubElement(thay_doi, q("pPr"))
    for con in ppr_cu_ban_sao:
        ten = etree.QName(con).localname
        if ten in ("rPr", "sectPr", "pPrChange"):
            continue
        ppr_trong.append(copy.deepcopy(con))

    ppr.remove(thay_doi)
    ppr.append(thay_doi)


def ban_sao_sach(the):
    """
    Bản sao của một thẻ, đã bỏ các dấu vết theo dõi thay đổi cũ.
    Dùng để lưu trạng thái "trước khi sửa".
    """
    ban_sao = copy.deepcopy(the)
    for ten in ("rPrChange", "pPrChange"):
        for con in ban_sao.findall(q(ten)):
            ban_sao.remove(con)
    return ban_sao
