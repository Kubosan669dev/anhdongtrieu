"""
Bài thử riêng cho bảng vần tiếng Việt.

Đây là chỗ rủi ro nhất của toàn bộ Nhóm B: thiếu một vần trong bảng thì MỌI từ
dùng vần đó đều bị báo sai. Vì vậy bảng vần cần một bài thử riêng, chạy trên
một tập từ tiếng Việt viết đúng, và yêu cầu **không được báo sai một từ nào**.

Khi bổ sung từ vựng mới cho hệ thống, thêm vào đây trước rồi mới sửa bảng vần.

Chạy:  python -m tests.kiem_bang_van
"""

from __future__ import annotations

import sys

from app.docs.tieng_viet import BoKiemAmTiet, tach_am_tiet
from app.rules.loader import nap_cau_hinh_chinh_ta

DO = "\033[91m"
XANH = "\033[92m"
DAM = "\033[1m"
RESET = "\033[0m"

# Văn bản hành chính viết đúng. Toàn bộ từ ở đây phải được chấp nhận.
VAN_BAN_DUNG = """
Ủy ban nhân dân phường Đông Triều kính trình Ủy ban nhân dân tỉnh Quảng Ninh
xem xét, phê duyệt chủ trương mua sắm trang thiết bị văn phòng phục vụ công tác
chuyên môn năm hai nghìn không trăm hai mươi sáu.
Căn cứ Luật Tổ chức chính quyền địa phương; Căn cứ Nghị định của Chính phủ về
công tác văn thư; Căn cứ Thông tư của Bộ Nội vụ hướng dẫn thể thức và kỹ thuật
trình bày văn bản hành chính; Căn cứ Quyết định của Thủ tướng Chính phủ.
Việc thực hiện phải bảo đảm nguyên tắc công khai, minh bạch, tiết kiệm, hiệu quả,
đúng quy định của pháp luật về đấu thầu và quản lý tài sản công.
Giao bộ phận chuyên môn chủ trì, phối hợp với các cơ quan, đơn vị có liên quan
triển khai, hướng dẫn, kiểm tra, đôn đốc và tổng hợp báo cáo kết quả.
Trong quá trình tổ chức thực hiện, nếu phát sinh khó khăn, vướng mắc, đề nghị
phản ánh kịp thời về Ủy ban nhân dân phường để xem xét, giải quyết.
Chủ tịch, Phó Chủ tịch, Trưởng các bộ phận chuyên môn, Thủ trưởng các đơn vị
trực thuộc và các tổ chức, cá nhân có liên quan chịu trách nhiệm thi hành.
Hồ sơ gồm: tờ trình, dự toán kinh phí, báo giá, biên bản xét chọn, hợp đồng,
biên bản nghiệm thu, biên bản thanh lý và các tài liệu khác có liên quan.
Nội dung chi bao gồm: chi thường xuyên, chi đầu tư phát triển, chi sự nghiệp
giáo dục, y tế, văn hóa, thể thao, khoa học công nghệ, bảo vệ môi trường.
Đề nghị các đồng chí nghiên cứu kỹ, chuẩn bị đầy đủ ý kiến tham gia, khẩn trương
hoàn thiện hồ sơ trước ngày ba mươi tháng sáu để kịp thời gian thẩm định.
Người lao động được hưởng chế độ tiền lương, phụ cấp, bảo hiểm xã hội, bảo hiểm
y tế, bảo hiểm thất nghiệp theo quy định hiện hành của pháp luật.
Khu vực quy hoạch có diện tích khoảng năm mươi héc ta, tiếp giáp đường tỉnh lộ,
thuận lợi cho việc kết nối giao thông và thu hút đầu tư.
Cán bộ, công chức, viên chức phải nêu cao tinh thần trách nhiệm, giữ gìn phẩm
chất đạo đức, kiên quyết đấu tranh phòng, chống tham nhũng, lãng phí, tiêu cực.
Chương trình chuyển đổi số được xây dựng đồng bộ, khả thi, phù hợp với điều kiện
thực tiễn, khai thác hiệu quả hạ tầng công nghệ thông tin sẵn có.
Kết quả rà soát cho thấy phần lớn hồ sơ đều hợp lệ, một số trường hợp còn thiếu
giấy tờ chứng minh nhân thân hoặc chưa xác nhận nơi cư trú.
Đề nghị Ủy ban nhân dân tỉnh quan tâm, tạo điều kiện bố trí nguồn vốn để địa
phương sớm khởi công, hoàn thành dự án đúng tiến độ đã cam kết.
Uy tín, quyền lợi hợp pháp và nguyện vọng chính đáng của công dân luôn được
tôn trọng, bảo vệ theo đúng Hiến pháp và pháp luật.
Ông bà, cô chú, anh chị em trong khu phố đã tích cực hưởng ứng, đóng góp ngày
công, tiền của để tu sửa nhà văn hóa và làm đường bê tông nội thôn.
Kính chuyển quý cơ quan xem xét, khuyến khích doanh nghiệp đầu tư vào lĩnh vực
nông nghiệp sạch, du lịch sinh thái, tiểu thủ công nghiệp truyền thống.
Kỹ thuật viên tiến hành khảo sát, đo đạc, lập bản đồ hiện trạng, xác định ranh
giới thửa đất, cắm mốc giới và bàn giao cho chủ đầu tư quản lý.
"""

# Từ riêng lẻ khó, chọn để phủ các vần ít gặp
TU_KHO = [
    "khuya", "khuỷu", "nguều", "ngoằn", "ngoéo", "quyệt", "huých", "khuếch",
    "thuở", "quở", "hoẵng", "loắt", "choắt", "xoèn", "roẹt", "ngoạm",
    "boong", "soóc", "moóc", "toong", "quần", "quật", "quây", "quấy",
    "tuềnh", "toàng", "uyển", "chuyển", "nguyệt", "khuyên", "tuyệt",
    "chiếc", "biếc", "tiệc", "xiêm", "kiềm", "hiểm", "khuỳnh", "quỳnh",
    "ruộng", "muống", "nguồn", "buồm", "chuộc", "guốc", "buốt", "cuội",
    "hươu", "rượu", "bướng", "trượt", "nướp", "cướp", "mướt", "ngượng",
    "hưu", "cứu", "lựu", "bưởi", "gửi", "ngửi", "sực", "vực",
    "yểm", "yến", "yểng", "yết", "yêu", "yên", "chuyền", "duyệt",
    "oách", "hoạch", "khoảnh", "loãng", "toán", "xoay", "hoài", "ngoại",
    "ếch", "chếch", "lệch", "kênh", "bệnh", "mềm", "tếu", "kêu",
    "nghiêng", "nghiệp", "nghiệm", "nghỉ", "nghĩa", "ngành", "nghèo",
    "giường", "giếng", "giẫm", "giục", "giữa", "giới", "giành",
]


def kiem_tra() -> int:
    cf = nap_cau_hinh_chinh_ta()
    bo_kiem = BoKiemAmTiet(cf.get("am_dau", []), cf.get("van", []))

    tat_ca: list[str] = [
        am for am, _ in tach_am_tiet(VAN_BAN_DUNG)
    ] + TU_KHO

    # Bỏ qua các cụm viết tắt như khi chạy thật
    can_kiem = [
        t for t in tat_ca if len(t) >= 2 and not t.isupper()
    ]

    bao_sai = sorted({t for t in can_kiem if not bo_kiem.hop_le(t)})

    print()
    print("=" * 70)
    print(f"{DAM}KIỂM TRA BẢNG VẦN{RESET}")
    print("=" * 70)
    print(f"  Số vần trong bảng      : {len(cf.get('van', []))}")
    print(f"  Số âm đầu trong bảng   : {len(cf.get('am_dau', []))}")
    print(f"  Số âm tiết đã kiểm     : {len(can_kiem)} ({len(set(can_kiem))} khác nhau)")
    print()

    if bao_sai:
        print(f"  {DO}✗ Báo sai {len(bao_sai)} từ viết ĐÚNG:{RESET}")
        for t in bao_sai:
            print(f"      {t}")
        print()
        print("  → Bổ sung vần còn thiếu vào backend/app/rules/chinh_ta.yaml")
        return 1

    print(f"  {XANH}✓ Không báo sai từ nào. Bảng vần phủ đủ tập thử.{RESET}")
    return 0


if __name__ == "__main__":
    sys.exit(kiem_tra())
