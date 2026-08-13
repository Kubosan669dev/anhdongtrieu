"""
Sinh ra các file .docx dùng để thử bộ kiểm tra.

Tạo hai file:
  - to-trinh-sai.docx  : tái hiện đúng những lỗi tìm thấy trên văn bản mẫu
                         mà anh/chị gửi, dùng làm bộ kiểm chứng
  - to-trinh-dung.docx : cùng nội dung nhưng đúng thể thức, dùng để bảo đảm
                         hệ thống KHÔNG báo lỗi khống trên văn bản chuẩn

Chạy:  python -m tests.tao_van_ban_thu
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Mm, Pt

CAN_LE = {
    "trai": WD_ALIGN_PARAGRAPH.LEFT,
    "giua": WD_ALIGN_PARAGRAPH.CENTER,
    "phai": WD_ALIGN_PARAGRAPH.RIGHT,
    "deu": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def thu_muc_mac_dinh() -> Path:
    """Trong Docker là /srv/data; chạy thẳng trên máy thì lấy thư mục data của dự án."""
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    if os.environ.get("TROLYVB_THU_MUC_DU_LIEU"):
        return Path(os.environ["TROLYVB_THU_MUC_DU_LIEU"]) / "mau-thu"
    trong_docker = Path("/srv/data")
    if trong_docker.exists():
        return trong_docker / "mau-thu"
    return Path(__file__).resolve().parents[2] / "data" / "mau-thu"


def them_doan(
    doc: Document,
    noi_dung: str = "",
    *,
    co_chu: float = 13,
    phong: str = "Times New Roman",
    dam: bool = False,
    nghieng: bool = False,
    can_le: str = "trai",
    gian_dong: float | None = None,
    cach_sau_pt: float | None = None,
    thut_dau_dong_cm: float | None = None,
):
    p = doc.add_paragraph()
    p.alignment = CAN_LE[can_le]

    pf = p.paragraph_format
    if gian_dong is not None:
        pf.line_spacing = gian_dong
    if cach_sau_pt is not None:
        pf.space_after = Pt(cach_sau_pt)
    if thut_dau_dong_cm is not None:
        pf.first_line_indent = Cm(thut_dau_dong_cm)

    if noi_dung:
        r = p.add_run(noi_dung)
        r.font.name = phong
        r.font.size = Pt(co_chu)
        r.bold = dam
        r.italic = nghieng
    return p


def dat_trang(doc: Document, le_trai_mm=30, le_phai_mm=15, le_tren_mm=20, le_duoi_mm=20):
    s = doc.sections[0]
    s.page_width = Mm(210)
    s.page_height = Mm(297)
    s.left_margin = Mm(le_trai_mm)
    s.right_margin = Mm(le_phai_mm)
    s.top_margin = Mm(le_tren_mm)
    s.bottom_margin = Mm(le_duoi_mm)


# ---------------------------------------------------------------------------
# Văn bản SAI — tái hiện các lỗi trên văn bản mẫu
# ---------------------------------------------------------------------------
def tao_van_ban_sai(duong_dan: Path) -> None:
    doc = Document()
    # Lỗi: lề trái 20mm (quy định 30-35), lề phải 25mm (quy định 15-20)
    dat_trang(doc, le_trai_mm=20, le_phai_mm=25, le_tren_mm=15, le_duoi_mm=20)

    them_doan(doc, "ỦY BAN NHÂN DÂN TỈNH QUẢNG NINH", co_chu=13, can_le="giua")
    them_doan(
        doc, "ỦY BAN NHÂN DÂN PHƯỜNG ĐÔNG TRIỀU", co_chu=13, dam=True, can_le="giua"
    )
    them_doan(
        doc,
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
        co_chu=13,
        dam=True,
        can_le="giua",
    )
    # Lỗi: tiêu ngữ không in đậm, cỡ 12 (quy định 13-14, đậm)
    them_doan(doc, "Độc lập - Tự do - Hạnh phúc", co_chu=12, dam=False, can_le="giua")

    # Lỗi 1: số ký hiệu sai cấu trúc — lặp "QĐ", năm sai vị trí
    them_doan(doc, "Số: 10/QĐ-2026/QĐ-TTg", co_chu=13, can_le="giua")

    # Lỗi: địa danh ngày tháng không in nghiêng
    them_doan(
        doc,
        "Đông Triều, ngày 25 tháng 11 năm 2025",
        co_chu=14,
        nghieng=False,
        can_le="phai",
    )
    them_doan(doc)

    them_doan(doc, "TỜ TRÌNH", co_chu=14, dam=True, can_le="giua")
    them_doan(
        doc,
        "Về việc đề nghị phê duyệt mua sắm thiết bị văn phòng năm 2026",
        co_chu=14,
        dam=True,
        can_le="giua",
    )
    them_doan(doc)

    # --- Phần căn cứ ---
    # Lỗi 7: trật tự sai — Thông tư (bậc 8) đứng trước Nghị định (bậc 6)
    them_doan(
        doc,
        "Căn cứ Thông tư số 01/2011/TT-BNV ngày 19 tháng 01 năm 2011 của Bộ Nội vụ "
        "hướng dẫn thể thức và kỹ thuật trình bày văn bản hành chính;",
        co_chu=14,
        gian_dong=2.0,  # Lỗi: giãn dòng 2.0 (quy định tối đa 1,5)
        thut_dau_dong_cm=1.0,
    )
    them_doan(
        doc,
        "Căn cứ Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 của Chính phủ "
        "về công tác văn thư;",
        co_chu=14,
        gian_dong=2.0,
        thut_dau_dong_cm=1.0,
    )
    # Lỗi 3: viện dẫn quyết định ngân sách của phường khác + thiếu chữ "của"
    them_doan(
        doc,
        "Căn cứ Quyết định số 2136/QĐ-UBND ngày 14/6/2025 UBND phường Yên Tử "
        "về việc giao dự toán ngân sách năm 2025;",
        co_chu=14,
        gian_dong=2.0,
        thut_dau_dong_cm=1.0,
    )
    # Lỗi 4: báo giá không phải căn cứ pháp lý
    them_doan(
        doc,
        "Căn cứ báo giá ngày 10/5/2026 của Công ty imob về thiết bị văn phòng;",
        co_chu=14,
        gian_dong=2.0,
        thut_dau_dong_cm=1.0,
    )
    # Lỗi 5: viện dẫn cơ quan đã giải thể
    them_doan(
        doc,
        "Căn cứ ý kiến của Phòng Tài chính - Kế hoạch thị xã Đông Triều "
        "tại cuộc họp ngày 20 tháng 5 năm 2026;",
        co_chu=14,
        gian_dong=2.0,
        thut_dau_dong_cm=1.0,
    )
    them_doan(doc)

    # --- Nội dung ---
    them_doan(
        doc,
        "Ủy ban nhân dân phường Đông Triều kính trình Ủy ban nhân dân tỉnh "
        "xem xét, phê duyệt chủ trương mua sắm thiết bị văn phòng phục vụ "
        "công tác chuyên môn năm 2026 như sau:",
        co_chu=14,
        gian_dong=2.0,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    # Lỗi 6: thiếu dấu phẩy trong cụm "sửa đổi, bổ sung"
    # và lỗi phông chữ ở đoạn này
    them_doan(
        doc,
        "Nội dung mua sắm thực hiện theo quy định hiện hành và các văn bản "
        "sửa đổi bổ sung có liên quan. Kính đề nghị quý cấp xem xét cho phép "
        "được triển khai thực hiện.",
        co_chu=14,
        phong="Arial",  # Lỗi: sai phông
        gian_dong=2.0,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(doc)
    them_doan(
        doc,
        "Ủy ban nhân dân phường Đông Triều kính trình Ủy ban nhân dân tỉnh "
        "xem xét, quyết định./.",
        co_chu=14,
        gian_dong=2.0,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(doc)

    # --- Nơi nhận và người ký ---
    them_doan(doc, "Nơi nhận:", co_chu=12, dam=True, nghieng=True)
    them_doan(doc, "- Như trên;", co_chu=11)
    them_doan(doc, "- Lưu: VT.", co_chu=11)
    them_doan(doc)
    them_doan(doc, "TM. ỦY BAN NHÂN DÂN", co_chu=14, dam=True, can_le="phai")
    them_doan(doc, "CHỦ TỊCH", co_chu=14, dam=True, can_le="phai")
    them_doan(doc)
    them_doan(doc)
    them_doan(doc, "Nguyễn Văn A", co_chu=14, dam=True, can_le="phai")

    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    doc.save(duong_dan)


# ---------------------------------------------------------------------------
# Văn bản ĐÚNG — dùng để kiểm tra hệ thống không báo lỗi khống
# ---------------------------------------------------------------------------
def tao_van_ban_dung(duong_dan: Path) -> None:
    doc = Document()
    dat_trang(doc, le_trai_mm=30, le_phai_mm=20, le_tren_mm=20, le_duoi_mm=20)

    them_doan(doc, "ỦY BAN NHÂN DÂN TỈNH QUẢNG NINH", co_chu=13, can_le="giua")
    them_doan(
        doc, "ỦY BAN NHÂN DÂN PHƯỜNG ĐÔNG TRIỀU", co_chu=13, dam=True, can_le="giua"
    )
    them_doan(
        doc,
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
        co_chu=13,
        dam=True,
        can_le="giua",
    )
    them_doan(doc, "Độc lập - Tự do - Hạnh phúc", co_chu=14, dam=True, can_le="giua")
    them_doan(doc, "Số: 15/TTr-UBND", co_chu=13, can_le="giua")
    them_doan(
        doc,
        "Đông Triều, ngày 05 tháng 3 năm 2026",
        co_chu=14,
        nghieng=True,
        can_le="phai",
    )
    them_doan(doc)

    them_doan(doc, "TỜ TRÌNH", co_chu=14, dam=True, can_le="giua")
    them_doan(
        doc,
        "Về việc đề nghị phê duyệt mua sắm thiết bị văn phòng năm 2026",
        co_chu=14,
        dam=True,
        can_le="giua",
    )
    them_doan(doc)

    them_doan(
        doc,
        "Căn cứ Luật Tổ chức chính quyền địa phương ngày 19 tháng 02 năm 2025;",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
    )
    them_doan(
        doc,
        "Căn cứ Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 của Chính phủ "
        "về công tác văn thư;",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
    )
    # KHÔNG viện dẫn Thông tư 01/2011/TT-BNV ở đây.
    #
    # Bản đầu của bài thử có dòng đó, và Nhóm C khi làm xong đã bắt được:
    # thông tư ấy đã bị chính Nghị định 30/2020 bãi bỏ, nên viện dẫn cả hai
    # cạnh nhau là mâu thuẫn. Tức là "văn bản đúng" của bài thử vốn đang sai
    # mà không ai thấy — đúng loại lỗi Nhóm C sinh ra để bắt.
    #
    # Dòng đó được chuyển sang to-trinh-sai.docx, nơi nó thuộc về.
    them_doan(
        doc,
        "Căn cứ Quyết định số 15/2026/QĐ-UBND ngày 20 tháng 01 năm 2026 của Ủy ban "
        "nhân dân tỉnh Quảng Ninh về phân cấp quản lý ngân sách;",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
    )
    them_doan(doc)

    them_doan(
        doc,
        "Ủy ban nhân dân phường Đông Triều kính trình Ủy ban nhân dân tỉnh "
        "xem xét, phê duyệt chủ trương mua sắm thiết bị văn phòng phục vụ "
        "công tác chuyên môn năm 2026.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(
        doc,
        "Ủy ban nhân dân phường Đông Triều kính trình Ủy ban nhân dân tỉnh "
        "xem xét, quyết định./.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(doc)

    them_doan(doc, "Nơi nhận:", co_chu=12, dam=True, nghieng=True)
    them_doan(doc, "- Như trên;", co_chu=11)
    them_doan(doc, "- Lưu: VT.", co_chu=11)
    them_doan(doc)
    them_doan(doc, "TM. ỦY BAN NHÂN DÂN", co_chu=14, dam=True, can_le="phai")
    them_doan(doc, "CHỦ TỊCH", co_chu=14, dam=True, can_le="phai")
    them_doan(doc)
    them_doan(doc)
    them_doan(doc, "Nguyễn Văn A", co_chu=14, dam=True, can_le="phai")

    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    doc.save(duong_dan)


# ---------------------------------------------------------------------------
# Văn bản có dữ liệu cá nhân và dấu độ mật — thử Nhóm E
# ---------------------------------------------------------------------------
def tao_van_ban_nhay_cam(duong_dan: Path) -> None:
    doc = Document()
    dat_trang(doc, le_trai_mm=30, le_phai_mm=20, le_tren_mm=20, le_duoi_mm=20)

    them_doan(doc, "MẬT", co_chu=13, dam=True, can_le="phai")
    them_doan(
        doc,
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
        co_chu=13,
        dam=True,
        can_le="giua",
    )
    them_doan(doc, "Độc lập - Tự do - Hạnh phúc", co_chu=14, dam=True, can_le="giua")
    them_doan(doc)

    them_doan(doc, "BÁO CÁO", co_chu=14, dam=True, can_le="giua")
    them_doan(
        doc,
        "Về việc rà soát hồ sơ đề nghị hỗ trợ của công dân",
        co_chu=14,
        dam=True,
        can_le="giua",
    )
    them_doan(doc)

    them_doan(
        doc,
        "Ông Nguyễn Văn B, sinh ngày 12/04/1978, số căn cước công dân "
        "022178004531, điện thoại 0912345678, thư điện tử nguyenvanb@gmail.com, "
        "địa chỉ tại khu phố 3, phường Đông Triều.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(
        doc,
        "Đề nghị chuyển khoản hỗ trợ vào số tài khoản 0021000123456 "
        "tại Ngân hàng Thương mại cổ phần Ngoại thương Việt Nam.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(
        doc,
        "Bà Trần Thị C, số căn cước công dân 022185006742, "
        "điện thoại 0987654321.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(
        doc,
        "Nội dung nêu trên thuộc danh mục bí mật nhà nước độ Mật "
        "theo quy định hiện hành.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(doc)

    them_doan(doc, "Nơi nhận:", co_chu=12, dam=True, nghieng=True)
    them_doan(doc, "- Như trên;", co_chu=11)
    them_doan(doc, "- Lưu: VT.", co_chu=11)
    them_doan(doc)
    them_doan(doc, "TM. ỦY BAN NHÂN DÂN", co_chu=14, dam=True, can_le="phai")
    them_doan(doc, "CHỦ TỊCH", co_chu=14, dam=True, can_le="phai")
    them_doan(doc)
    them_doan(doc, "Nguyễn Văn A", co_chu=14, dam=True, can_le="phai")

    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    doc.save(duong_dan)


# ---------------------------------------------------------------------------
# Văn bản có lỗi chính tả và dấu câu — thử Nhóm B
# ---------------------------------------------------------------------------
def tao_van_ban_chinh_ta(duong_dan: Path) -> None:
    doc = Document()
    dat_trang(doc, le_trai_mm=30, le_phai_mm=20, le_tren_mm=20, le_duoi_mm=20)

    them_doan(
        doc, "ỦY BAN NHÂN DÂN PHƯỜNG ĐÔNG TRIỀU", co_chu=13, dam=True, can_le="giua"
    )
    them_doan(
        doc,
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
        co_chu=13,
        dam=True,
        can_le="giua",
    )
    them_doan(doc, "Độc lập - Tự do - Hạnh phúc", co_chu=14, dam=True, can_le="giua")
    them_doan(doc, "Số: 27/BC-UBND", co_chu=13, can_le="giua")
    them_doan(
        doc,
        "Đông Triều, ngày 05 tháng 3 năm 2026",
        co_chu=14,
        nghieng=True,
        can_le="phai",
    )
    them_doan(doc)

    them_doan(doc, "BÁO CÁO", co_chu=14, dam=True, can_le="giua")
    them_doan(
        doc,
        "Về kết quả thực hiện nhiệm vụ quý I năm 2026",
        co_chu=14,
        dam=True,
        can_le="giua",
    )
    them_doan(doc)

    # Lỗi: khoảng trắng trước dấu phẩy, hai khoảng trắng, thiếu cách sau dấu
    them_doan(
        doc,
        "Trong quý I , Ủy ban nhân dân phường đã  tổ chức triển khai "
        "các nhiệm vụ trọng tâm,bảo đảm tiến độ đề ra.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    # Lỗi: lặp từ, chữ đầu câu không viết hoa
    them_doan(
        doc,
        "Công tác cải cách hành chính được được đẩy mạnh. các thủ tục "
        "hành chính đã được rà soát, đơn giản hóa.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    # Lỗi: thiếu dấu tiếng Việt
    them_doan(
        doc,
        "Ban hành 12 quyet dinh và 05 ke hoach về cong tac chuyên môn "
        "theo đúng thẩm quyền.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    # Lỗi: âm tiết sai cấu trúc, danh từ riêng viết thường
    them_doan(
        doc,
        "Đã trình chính phủ xem xét phương án bố trí ngân sáchh cho "
        "hạng mục sửa chữa trụ sở làm việcc.",
        co_chu=14,
        gian_dong=1.5,
        cach_sau_pt=6,
        thut_dau_dong_cm=1.0,
        can_le="deu",
    )
    them_doan(doc)

    them_doan(doc, "Nơi nhận:", co_chu=12, dam=True, nghieng=True)
    them_doan(doc, "- Như trên;", co_chu=11)
    them_doan(doc, "- Lưu: VT.", co_chu=11)
    them_doan(doc)
    them_doan(doc, "TM. ỦY BAN NHÂN DÂN", co_chu=14, dam=True, can_le="phai")
    them_doan(doc, "CHỦ TỊCH", co_chu=14, dam=True, can_le="phai")
    them_doan(doc)
    them_doan(doc, "Nguyễn Văn A", co_chu=14, dam=True, can_le="phai")

    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    doc.save(duong_dan)


def tao_van_ban_ky_tu_la(duong_dan: Path) -> None:
    """
    Văn bản đúng hoàn toàn, chỉ khác ở chỗ vài chữ cái là ký tự Kirin.

    Dựng bằng cách tạo bản đúng rồi thay ký tự thẳng trong XML — đúng y cơ chế
    xảy ra ngoài đời: người soạn chép số ký hiệu từ trang mạng vào Word, chép
    theo luôn ký tự lạ mà không ai nhìn ra.

    Vì bản gốc cho 0 lỗi, mọi lỗi mà bài thử này báo đều chắc chắn do ký tự lạ.
    """
    import shutil
    import tempfile
    import zipfile

    with tempfile.TemporaryDirectory() as thu_muc_tam:
        ban_dung = Path(thu_muc_tam) / "goc.docx"
        tao_van_ban_dung(ban_dung)

        with zipfile.ZipFile(ban_dung) as nen:
            cac_muc = {ten: nen.read(ten) for ten in nen.namelist()}

    xml = cac_muc["word/document.xml"].decode("utf-8")

    # "Số: 15/TTr-UBND"  ->  chữ B là Kirin В (U+0412)
    xml = xml.replace("15/TTr-UBND", "15/TTr-UBВD")
    # Trong một căn cứ: chữ C của "CP" thành Kirin С (U+0421)
    xml = xml.replace("NĐ-CP", "NĐ-СP", 1)

    cac_muc["word/document.xml"] = xml.encode("utf-8")

    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(duong_dan, "w", zipfile.ZIP_DEFLATED) as nen:
        for ten, noi_dung in cac_muc.items():
            nen.writestr(ten, noi_dung)


if __name__ == "__main__":
    thu_muc_ra = thu_muc_mac_dinh()
    thu_muc_ra.mkdir(parents=True, exist_ok=True)
    tao_van_ban_sai(thu_muc_ra / "to-trinh-sai.docx")
    tao_van_ban_dung(thu_muc_ra / "to-trinh-dung.docx")
    tao_van_ban_nhay_cam(thu_muc_ra / "bao-cao-nhay-cam.docx")
    tao_van_ban_chinh_ta(thu_muc_ra / "bao-cao-sai-chinh-ta.docx")
    tao_van_ban_ky_tu_la(thu_muc_ra / "to-trinh-ky-tu-la.docx")
    print(f"Đã tạo văn bản thử trong {thu_muc_ra}")
