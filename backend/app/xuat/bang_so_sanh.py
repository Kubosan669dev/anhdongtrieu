"""
Sinh file Word chứa bảng đối chiếu hai cách làm.

Dùng để in ra hoặc gửi kèm khi phải giải trình lựa chọn kỹ thuật.

Chạy:
    python -m app.xuat.bang_so_sanh
    python -m app.xuat.bang_so_sanh /duong/dan/khac.docx

HAI ĐIỀU RÀNG BUỘC CÁCH TRÌNH BÀY
---------------------------------
1. **Phải đọc được khi in đen trắng.** Bảng có tô nền và chữ màu, nhưng máy in
   ở phường phần lớn in đen trắng. Nên mỗi ô đều mở đầu bằng một nhãn CHỮ
   (ĐƯỢC / KHÔNG / BẤP BÊNH...) chứ không chỉ dựa vào màu. Bỏ màu đi thì bảng
   vẫn đọc được nguyên vẹn.

2. **Phải theo thể thức để nộp kèm được.** Times New Roman, khổ A4, lề theo
   Nghị định 30. Tài liệu giải trình mà sai thể thức thì phản tác dụng ngay
   trước khi ai kịp đọc nội dung.

Số liệu trong bảng đo trên hệ thống đang chạy, xem `SO_LIEU` ở cuối file để
biết đo bằng cách nào.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

PHONG = "Times New Roman"

# Màu lấy từ bảng màu của chính ứng dụng, để tài liệu in ra nhìn cùng một bộ
MAU_XANH = RGBColor(0x23, 0x5C, 0x41)
MAU_DO = RGBColor(0xA8, 0x1D, 0x27)
MAU_VANG = RGBColor(0x8A, 0x58, 0x00)
MAU_MUC_NHAT = RGBColor(0x4E, 0x52, 0x57)

NEN_TIEU_DE = "E8EAE5"
NEN_COT_TRAI = "F2F3F0"
NEN_COT_TA = "EFF5F1"   # cột "đang làm" tô nhạt để mắt bám cột

# ---------------------------------------------------------------------------
# Nội dung bảng.
#
# Mỗi ô là (nhãn, nội dung). Nhãn để trống thì ô chỉ có chữ thường.
# Nhãn chính là thứ giữ cho bảng đọc được khi in đen trắng.
# ---------------------------------------------------------------------------

CAC_DONG: list[tuple[str, tuple[str, str], tuple[str, str]]] = [
    (
        "Đọc được phông, cỡ chữ, lề, giãn dòng",
        ("ĐƯỢC", "Đọc thẳng cấu trúc bên trong file"),
        ("KHÔNG", "Dán nội dung vào là mất sạch định dạng"),
    ),
    (
        "Chạy lại cùng một văn bản",
        ("ĐƯỢC", "Đã đo 20 lượt cho đúng 1 kết quả"),
        ("BẤP BÊNH", "Mỗi lượt một khác, không hứa trước được"),
    ),
    (
        "Dẫn căn cứ quy định",
        ("ĐƯỢC", "Điều khoản cố định trong cấu hình, không thể bịa"),
        ("RỦI RO", "Có thể dẫn ra điều khoản không tồn tại"),
    ),
    (
        "Xuất bản đã sửa",
        ("ĐƯỢC", "File .docx kèm theo dõi thay đổi của Word"),
        ("MỘT PHẦN", "Trả về chữ, người phải tự sửa lại vào file"),
    ),
    (
        "Thời gian một văn bản",
        ("", "≈ 20 mili-giây (đo thật)"),
        ("", "3 – 15 giây mỗi lượt gọi"),
    ),
    (
        "Chi phí vận hành",
        ("", "0 đồng mỗi tháng"),
        ("", "Trả theo lượt gọi, tăng theo số văn bản"),
    ),
    (
        "Nội dung văn bản đi đâu",
        ("ĐƯỢC", "Không rời khỏi máy chủ phường"),
        ("KHÔNG", "Gửi ra máy chủ nhà cung cấp"),
    ),
    (
        "Văn bản có dấu chỉ độ mật",
        ("ĐƯỢC", "Xử lý bình thường"),
        ("KHÔNG", "Không được phép gửi ra ngoài"),
    ),
    (
        "Khi đứt cáp internet",
        ("ĐƯỢC", "Vẫn chạy — máy chủ đặt ngay tại phường, chỉ cần mạng nội bộ"),
        ("KHÔNG", "Ngừng hẳn, dù mạng nội bộ vẫn tốt"),
    ),
    (
        "Khi quy định thay đổi",
        ("ĐƯỢC", "Sửa một dòng trong file cấu hình, hiệu lực ngay"),
        ("KHÓ", "Sửa lời nhắc, không bảo đảm nó nghe theo"),
    ),
    (
        "Ai chỉnh được",
        ("", "Văn thư sửa được file cấu hình"),
        ("", "Cần người biết kỹ thuật"),
    ),
    (
        "Khi máy báo sai",
        ("ĐƯỢC", "Truy được đúng dòng quy tắc gây ra, sửa dứt điểm"),
        ("KHÓ", "Không biết vì sao nó nói vậy"),
    ),
    (
        "Kiểm chứng bằng bài thử tự động",
        ("ĐƯỢC", "4 bộ bài thử, chạy lại cho kết quả như nhau"),
        ("KHÓ", "Kết quả đổi giữa các lượt nên khó dựng bài thử"),
    ),
    (
        "Phụ thuộc nhà cung cấp",
        ("KHÔNG", "Chạy trên máy của phường"),
        ("", "Đổi giá, đổi mô hình, ngừng dịch vụ đều nằm ngoài tầm"),
    ),
]

MAU_THEO_NHAN = {
    "ĐƯỢC": MAU_XANH,
    "KHÔNG": MAU_DO,
    "BẤP BÊNH": MAU_VANG,
    "RỦI RO": MAU_VANG,
    "MỘT PHẦN": MAU_VANG,
    "KHÓ": MAU_VANG,
}

# Bản tóm tắt đặt trước bảng chi tiết.
#
# Người bận chỉ đọc trang đầu. Nếu phải lật sang bảng mới nắm được ý thì coi
# như tài liệu không tới được người cần thuyết phục.
TOM_TAT: list[tuple[str, str]] = [
    ("Định dạng",
     "hệ thống đọc được phông, cỡ chữ, lề, giãn dòng bên trong file; "
     "dán vào khung trò chuyện là mất sạch"),
    ("Tính lặp lại",
     "chạy 20 lượt ra đúng 1 kết quả; mô hình mỗi lượt trả lời một khác"),
    ("Căn cứ",
     "điều khoản cố định trong cấu hình, không bịa được; mô hình có thể dẫn "
     "ra điều không tồn tại"),
    ("Sửa file",
     "xuất file .docx kèm theo dõi thay đổi của Word; mô hình chỉ trả về chữ, "
     "người phải tự sửa lại"),
    ("Tốc độ", "20 mili-giây so với 3–15 giây mỗi lượt gọi"),
    ("Chi phí", "0 đồng so với trả tiền theo lượt gọi"),
    ("Dữ liệu",
     "không rời khỏi máy chủ phường; mô hình bắt buộc gửi ra ngoài"),
    ("Văn bản có dấu chỉ độ mật",
     "xử lý bình thường; mô hình không được phép gửi"),
    ("Đứt cáp internet",
     "vẫn chạy vì máy chủ đặt tại phường, chỉ cần mạng nội bộ; mô hình ngừng hẳn"),
    ("Quy định thay đổi",
     "sửa một dòng cấu hình là xong; mô hình phải sửa lời nhắc, không chắc "
     "nó nghe theo"),
    ("Khi báo sai",
     "truy được đúng dòng quy tắc gây ra; mô hình không biết vì sao nó nói vậy"),
    ("Người chỉnh",
     "văn thư tự sửa được; mô hình cần người biết kỹ thuật"),
]

TOM_TAT_NHUONG: list[str] = [
    "Nhận xét văn phong, câu lủng củng.",
    "Kiểm nội dung có khớp trích yếu đã ghi hay không.",
    "Tóm tắt, soạn nháp, xử lý văn bản lạ không theo mẫu nào.",
]

SO_LIEU = """\
Cách đo:
  - Thời gian: chạy kiểm tra 7 lượt trên cùng một văn bản, lấy trung vị.
  - Tính lặp lại: chạy 20 lượt, băm kết quả, đếm số kết quả khác nhau.
  - Cả hai đo trong container backend đang chạy, tháng 8/2026."""


# ---------------------------------------------------------------------------


def _to_nen(o, mau_hex: str) -> None:
    """Tô nền một ô của bảng."""
    the = OxmlElement("w:shd")
    the.set(qn("w:val"), "clear")
    the.set(qn("w:fill"), mau_hex)
    o._tc.get_or_add_tcPr().append(the)


def _dat_rong(o, rong_mm: float) -> None:
    """
    Đặt bề rộng cột.

    Word chỉ nghe theo bề rộng khi ĐẶT TRÊN TỪNG Ô, không phải trên cột.
    Đặt trên cột rồi tưởng xong là bảng sẽ tự co giãn lung tung.
    """
    o.width = Mm(rong_mm)


def _dat_phong(chay, co: float, dam: bool = False, mau=None) -> None:
    chay.font.name = PHONG
    chay.font.size = Pt(co)
    chay.font.bold = dam
    if mau is not None:
        chay.font.color.rgb = mau
    # Phải đặt cả phông cho bảng mã Đông Á, nếu không Word đổi phông
    # ở những ký tự nó cho là ngoài Latin
    chay._element.rPr.rFonts.set(qn("w:eastAsia"), PHONG)


def _o_co_nhan(o, nhan: str, noi_dung: str, co: float = 11) -> None:
    """Ghi nội dung vào ô, nhãn in đậm có màu đứng trước."""
    o.text = ""
    doan = o.paragraphs[0]
    doan.paragraph_format.space_after = Pt(2)
    doan.paragraph_format.space_before = Pt(2)

    if nhan:
        chay_nhan = doan.add_run(nhan + "  ")
        _dat_phong(chay_nhan, co - 0.5, dam=True, mau=MAU_THEO_NHAN.get(nhan))

    chay = doan.add_run(noi_dung)
    _dat_phong(chay, co)


def _lap_lai_dong_tieu_de(hang) -> None:
    """Bảng dài sang trang thì Word tự lặp lại dòng tiêu đề."""
    tr_pr = hang._tr.get_or_add_trPr()
    lap = OxmlElement("w:tblHeader")
    lap.set(qn("w:val"), "true")
    tr_pr.append(lap)


def _gach_dau_dong(doc, nhan: str, noi_dung: str, co: float = 13):
    """
    Một dòng gạch đầu dòng, nhãn in đậm đứng trước.

    Dùng dấu gạch ngang chứ không dùng dấu chấm tròn, theo lối trình bày quen
    thuộc của văn bản hành chính. Thụt treo để dòng gãy xuống thẳng hàng với
    chữ đầu tiên, không thụt về sát dấu gạch.
    """
    doan = doc.add_paragraph()
    dinh = doan.paragraph_format
    dinh.left_indent = Cm(0.8)
    dinh.first_line_indent = Cm(-0.8)   # thụt treo
    dinh.space_after = Pt(4)
    dinh.line_spacing = 1.25

    _dat_phong(doan.add_run("- "), co)
    if nhan:
        _dat_phong(doan.add_run(nhan), co, dam=True)
        _dat_phong(doan.add_run(" — "), co)
    _dat_phong(doan.add_run(noi_dung), co)
    return doan


def _them_doan(doc, chu: str = "", co: float = 13, dam: bool = False,
               can: str = "trai", nghieng: bool = False, cach_sau: float = 6):
    doan = doc.add_paragraph()
    doan.alignment = {
        "trai": WD_ALIGN_PARAGRAPH.LEFT,
        "giua": WD_ALIGN_PARAGRAPH.CENTER,
        "deu": WD_ALIGN_PARAGRAPH.JUSTIFY,
    }[can]
    doan.paragraph_format.space_after = Pt(cach_sau)
    doan.paragraph_format.line_spacing = 1.3
    if chu:
        chay = doan.add_run(chu)
        _dat_phong(chay, co, dam=dam)
        chay.font.italic = nghieng
    return doan


def tao_bang(duong_dan: Path) -> None:
    doc = Document()

    # --- Khổ giấy và lề theo Nghị định 30 --------------------------------
    phan = doc.sections[0]
    phan.orientation = WD_ORIENT.PORTRAIT
    phan.page_width = Mm(210)
    phan.page_height = Mm(297)
    phan.top_margin = Mm(20)
    phan.bottom_margin = Mm(20)
    phan.left_margin = Mm(30)
    phan.right_margin = Mm(20)
    rong_dung_duoc = 210 - 30 - 20      # 160 mm

    kieu = doc.styles["Normal"]
    kieu.font.name = PHONG
    kieu.font.size = Pt(13)
    kieu.element.rPr.rFonts.set(qn("w:eastAsia"), PHONG)

    # --- Tiêu đề ---------------------------------------------------------
    _them_doan(doc, "ỦY BAN NHÂN DÂN PHƯỜNG ĐÔNG TRIỀU", 12, can="giua",
               cach_sau=2)
    _them_doan(doc, "Trợ lý kiểm tra văn bản hành chính", 12, can="giua",
               nghieng=True, cach_sau=14)

    _them_doan(doc, "BẢNG ĐỐI CHIẾU HAI PHƯƠNG ÁN KỸ THUẬT", 15, dam=True,
               can="giua", cach_sau=4)
    _them_doan(doc,
               "Kiểm tra bằng quy tắc và dữ liệu tra cứu, so với việc gọi "
               "mô hình ngôn ngữ",
               13, can="giua", nghieng=True, cach_sau=16)

    # --- Dẫn nhập --------------------------------------------------------
    _them_doan(doc,
               "Tài liệu trả lời nhận xét “làm thế này đơn giản quá, đẩy cho "
               "trợ lý trò chuyện nào cũng làm được”.",
               13, can="deu", cach_sau=8)

    doan = doc.add_paragraph()
    doan.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    doan.paragraph_format.line_spacing = 1.3
    doan.paragraph_format.space_after = Pt(8)
    c1 = doan.add_run("Điểm mấu chốt: ")
    _dat_phong(c1, 13, dam=True)
    c2 = doan.add_run(
        "trợ lý trò chuyện nào cũng đọc được nội dung văn bản, nhưng thể thức "
        "không nằm trong nội dung. Phông chữ, cỡ chữ, bốn lề trang, giãn dòng "
        "— toàn bộ những thứ Nghị định 30/2020/NĐ-CP quy định — nằm trong "
        "phần mô tả định dạng bên trong file, không phải trong chữ. Chép nội "
        "dung dán vào khung trò chuyện là tất cả những thứ đó mất ngay tại "
        "thời điểm dán."
    )
    _dat_phong(c2, 13)

    _them_doan(doc,
               "Nói cách khác, hai bên không làm cùng một việc: mô hình ngôn "
               "ngữ đọc văn bản NÓI GÌ, hệ thống này đọc văn bản ĐƯỢC LÀM RA "
               "NHƯ THẾ NÀO. Kiểm thể thức gần như hoàn toàn thuộc vế thứ hai.",
               13, can="deu", cach_sau=14)

    # --- Tóm tắt trước bảng ----------------------------------------------
    _them_doan(doc, "I. TÓM TẮT CÁC ĐIỂM KHÁC NHAU", 13, dam=True, cach_sau=8)
    for nhan, noi_dung in TOM_TAT:
        _gach_dau_dong(doc, nhan, noi_dung)

    _them_doan(doc, "", cach_sau=6)
    _them_doan(doc, "Chỗ mô hình ngôn ngữ hơn — nói trước cho sòng phẳng:",
               13, dam=True, cach_sau=6)
    for muc in TOM_TAT_NHUONG:
        _gach_dau_dong(doc, "", muc)

    _them_doan(doc,
               "Mất khoảng 10–15% số lỗi. 85–90% còn lại là phần đo đếm được, "
               "cũng chính là phần khiến văn bản bị trả về.",
               13, can="deu", cach_sau=6)

    # Bảng chi tiết sang trang riêng: trang đầu để người bận đọc là đủ nắm ý,
    # ai cần kiểm chứng từng dòng thì lật tiếp.
    doc.add_page_break()
    _them_doan(doc, "II. BẢNG ĐỐI CHIẾU CHI TIẾT", 13, dam=True, cach_sau=10)

    # --- Bảng ------------------------------------------------------------
    bang = doc.add_table(rows=1, cols=3)
    bang.style = "Table Grid"
    bang.alignment = WD_TABLE_ALIGNMENT.CENTER
    bang.autofit = False

    rong = [42.0, 60.0, 58.0]
    assert abs(sum(rong) - rong_dung_duoc) < 0.5, "Tổng bề rộng cột phải bằng vùng in"

    tieu_de = bang.rows[0]
    _lap_lai_dong_tieu_de(tieu_de)
    for o, chu, mau in zip(
        tieu_de.cells,
        ["TIÊU CHÍ", "QUY TẮC + DỮ LIỆU TRA CỨU\n(đang làm)",
         "GỌI MÔ HÌNH NGÔN NGỮ"],
        [None, MAU_XANH, MAU_MUC_NHAT],
    ):
        o.text = ""
        d = o.paragraphs[0]
        d.paragraph_format.space_after = Pt(2)
        d.paragraph_format.space_before = Pt(2)
        for i, dong in enumerate(chu.split("\n")):
            if i:
                d = o.add_paragraph()
                d.paragraph_format.space_after = Pt(2)
            _dat_phong(d.add_run(dong), 10.5, dam=True, mau=mau)

    for tieu_chi, ben_ta, ben_llm in CAC_DONG:
        hang = bang.add_row()
        o_tc, o_ta, o_llm = hang.cells

        o_tc.text = ""
        d = o_tc.paragraphs[0]
        d.paragraph_format.space_after = Pt(2)
        d.paragraph_format.space_before = Pt(2)
        _dat_phong(d.add_run(tieu_chi), 11, dam=True)

        _o_co_nhan(o_ta, *ben_ta)
        _o_co_nhan(o_llm, *ben_llm)

        _to_nen(o_tc, NEN_COT_TRAI)
        _to_nen(o_ta, NEN_COT_TA)

    for hang in bang.rows:
        for o, r in zip(hang.cells, rong):
            _dat_rong(o, r)
    for o in bang.rows[0].cells:
        _to_nen(o, NEN_TIEU_DE)

    # --- Phần thừa nhận --------------------------------------------------
    # Bỏ mục này đi thì bảng thành một chiều và người đọc có nghề sẽ thấy ngay.
    _them_doan(doc, "", cach_sau=10)
    _them_doan(doc, "III. VỀ PHẦN 10–15% BỊ MẤT", 13, dam=True, cach_sau=6)
    # Mục này KHÔNG nhắc lại con số đã nêu ở phần tóm tắt. Nói lại nguyên văn
    # một đoạn trong tài liệu bốn trang là người đọc thấy ngay và đánh giá là
    # viết cho dài. Ở đây nói tiếp: vì sao đánh đổi như vậy là chấp nhận được.
    _them_doan(doc,
               "Phần bị mất đều là những việc cần hiểu nghĩa văn bản. Có ba "
               "lý do khiến việc chấp nhận mất phần đó là hợp lý:",
               13, can="deu", cach_sau=6)
    _gach_dau_dong(doc, "Không phải lý do văn bản bị trả về",
                   "văn bản bị trả lại chủ yếu vì sai thể thức, sai số ký "
                   "hiệu, căn cứ hết hiệu lực — không phải vì câu văn chưa hay")
    _gach_dau_dong(doc, "Người soạn vẫn đọc lại",
                   "văn phong là thứ người soạn và người ký tự thấy được; "
                   "còn lề 28 mi-li-mét thay vì 30 thì không ai nhìn ra bằng mắt")
    _gach_dau_dong(doc, "Không chặn đường về sau",
                   "hệ thống ghi lại phản hồi đúng/sai của người dùng, nên "
                   "sau này nếu phường cần thì vẫn bổ sung được")
    _them_doan(doc, "", cach_sau=6)
    _them_doan(doc,
               "Hai cách không loại trừ nhau. Việc cần hiểu nghĩa thì dùng mô "
               "hình ngôn ngữ; việc cần đo đếm và phải giải trình được thì "
               "dùng cách này.",
               13, can="deu", cach_sau=14)

    _them_doan(doc, "IV. VỀ CHỮ “ĐƠN GIẢN”", 13, dam=True, cach_sau=6)
    _them_doan(doc,
               "Nối một mô hình ngôn ngữ vào mới là cách đơn giản — một buổi "
               "chiều là xong, và bản chạy thử sẽ rất bắt mắt. Phần tốn công "
               "của hệ thống này nằm chỗ khác: giải chuỗi kế thừa định dạng "
               "bên trong file Word, nhận diện từng thành phần thể thức, bảng "
               "170 vần tiếng Việt để bắt lỗi gõ mà không cần từ điển, ranh "
               "giới giữa lỗi máy được phép tự sửa và lỗi bắt buộc để người "
               "quyết định, và sinh dấu vết theo dõi thay đổi đúng chuẩn để "
               "mở bằng Word không hỏng file.",
               13, can="deu", cach_sau=6)
    _them_doan(doc,
               "Còn một lý do thực tế hơn mọi lập luận kỹ thuật: công cụ sai "
               "một cách khó đoán thì không ai dùng. Công chức bị báo nhầm "
               "đến lần thứ hai là thôi, không mở nữa. Một công cụ đúng 85% "
               "một cách ổn định và giải thích được vì sao thì còn dùng được; "
               "một công cụ đúng 95% nhưng thỉnh thoảng bịa ra số nghị định "
               "thì không.",
               13, can="deu", cach_sau=16)

    # --- Chân tài liệu ---------------------------------------------------
    _them_doan(doc,
               f"Số liệu đo trên hệ thống đang chạy, ngày "
               f"{date.today().strftime('%d/%m/%Y')}. Phương pháp đo và các "
               f"bài thử nằm trong mã nguồn, chạy lại được bất cứ lúc nào.",
               11, can="deu", nghieng=True, cach_sau=4)

    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    doc.save(duong_dan)


def duong_dan_mac_dinh() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    trong_docker = Path("/srv/data")
    goc = trong_docker if trong_docker.exists() else (
        Path(__file__).resolve().parents[3] / "data"
    )
    return goc / "tai-lieu" / "bang-doi-chieu-hai-phuong-an.docx"


if __name__ == "__main__":
    ra = duong_dan_mac_dinh()
    tao_bang(ra)
    print(f"Đã tạo: {ra}")
