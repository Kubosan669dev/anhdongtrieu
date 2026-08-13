# Trợ lý kiểm tra văn bản hành chính — Phường Đông Triều

Ứng dụng web nội bộ giúp công chức phường kiểm tra văn bản trước khi trình ký:
thể thức theo Nghị định 30/2020/NĐ-CP, cấu trúc số ký hiệu, trật tự căn cứ pháp lý,
và các cơ quan đã giải thể sau sắp xếp bộ máy hai cấp.

**Chi phí vận hành: 0 đồng.** Không gọi dịch vụ AI trả phí. Toàn bộ kiểm tra chạy
bằng mã lập trình và tra cứu cấu hình, ngay trên máy chủ của phường. Nội dung văn
bản không rời khỏi phường, và file tải lên bị xóa ngay sau khi kiểm tra xong.

Xem bản kế hoạch đầy đủ tại [KE-HOACH.md](KE-HOACH.md).

---

## Chạy hệ thống

Yêu cầu: Docker Desktop đang chạy.

```bash
docker compose up -d
```

- Giao diện: http://localhost:3000
- API: http://localhost:8000
- Tài liệu API tự sinh: http://localhost:8000/docs

Dừng lại:

```bash
docker compose down
```

Khi triển khai thật trong mạng LAN của phường, người dùng truy cập bằng địa chỉ
nội bộ của máy chủ, ví dụ `http://192.168.1.50:3000`.

---

## Đặt lên máy chủ của phường

Hệ thống chạy **hoàn toàn trong mạng nội bộ**. Cần phân biệt hai thứ mà tiếng
Việt đều gọi là "mạng":

| | Mất thì sao |
|---|---|
| **Internet** (đứt cáp, hỏng phía nhà mạng) | **Không ảnh hưởng.** Vẫn kiểm tra bình thường |
| **Mạng nội bộ** (hỏng switch, mất điện) | Không ai vào được — nhưng lúc đó cũng không ai làm việc |

Đã kiểm chứng thật: chạy toàn bộ bài thử trong container **không có lấy một
giao diện mạng nào** (`docker run --network none`), kết quả giống hệt khi có mạng.

```bash
docker run --rm --network none \
  -v "$PWD/backend/app:/srv/app" \
  -v "$PWD/backend/tests:/srv/tests" \
  -v "$PWD/data:/srv/data" \
  -w /srv webappchatbot-backend \
  python -m tests.chay_thu
```

Chỉ **bộ thu thập văn bản pháp luật** cần internet, và đó là việc quản trị chạy
thỉnh thoảng — mất mạng thì kho không được cập nhật, còn kiểm tra vẫn chạy trên
kho sẵn có.

### Các bước đặt lên máy chủ

1. Cài Docker Desktop trên máy sẽ làm máy chủ, đặt cho nó **địa chỉ IP tĩnh**.
2. Chép cả thư mục dự án sang, chạy `docker compose up -d`.
3. Mở tường lửa Windows cho hai cổng **3000** và **8000**.
4. Người dùng mở `http://<địa-chỉ-máy-chủ>:3000`, ví dụ `http://192.168.1.50:3000`.

**Không phải sửa cấu hình gì thêm.** Giao diện tự lấy đúng tên máy đang phục vụ
trang rồi gọi backend ở cổng 8000 trên chính máy đó.

Chỉ đặt `NEXT_PUBLIC_API_URL` khi backend nằm ở **một máy khác** với frontend.

### Hai chỗ từng làm hỏng việc triển khai

Ghi lại vì cả hai đều có biểu hiện giống nhau — *"không kết nối được máy chủ"*
trong khi máy chủ vẫn chạy tốt — nên rất mất công dò:

- **Ghi cứng `localhost` làm địa chỉ backend.** Người dùng mở trang từ máy khác
  thì trình duyệt gọi vào chính máy của họ, không phải máy chủ. Đã bỏ, thay bằng
  tự dò trong [page.tsx](frontend/app/page.tsx).
- **CORS thiếu dải địa chỉ nội bộ.** Phải phủ đủ cả ba dải riêng: `192.168.0.0/16`,
  `10.0.0.0/8` và `172.16.0.0/12`. Bản đầu thiếu dải 172 — mạng nào dùng dải đó
  là hỏng. Xem `DAI_NOI_BO` trong [main.py](backend/app/main.py).

---

## Kiểm chứng bộ kiểm tra

Sinh ba văn bản mẫu — một bản cố ý sai đúng những lỗi tìm thấy trên tờ trình thật,
một bản đúng thể thức, một bản chứa dữ liệu cá nhân và dấu độ mật — rồi chạy
kiểm tra và in kết quả ra màn hình:

```bash
docker compose exec backend python -m tests.tao_van_ban_thu
docker compose exec backend python -m tests.chay_thu
docker compose exec backend python -m tests.chay_thu_sua
docker compose exec backend python -m tests.chay_thu_doi_chieu
docker compose exec backend python -m tests.chay_thu_can_cu
docker compose exec backend python -m tests.kiem_bang_van
```

Kết quả mong đợi:

| Văn bản mẫu | Kết quả |
|---|---|
| `to-trinh-dung.docx` | **0 lỗi** — không báo khống trên văn bản chuẩn |
| `to-trinh-sai.docx` | **20 lỗi**, gồm đủ 7 lỗi nghiệp vụ đã xác định trên văn bản thật |
| `to-trinh-ky-tu-la.docx` | **2 lỗi** — ký tự Kirin trà trộn trong số ký hiệu và căn cứ |
| `bao-cao-nhay-cam.docx` | **8 lỗi** — dấu độ mật, số tài khoản, căn cước, điện thoại, thư điện tử, ngày sinh |
| `bao-cao-sai-chinh-ta.docx` | **8 lỗi** Nhóm B — dấu câu, lặp từ, thiếu dấu, âm tiết sai, viết hoa |

Thử riêng bộ sửa file:

```bash
docker compose exec backend python -m tests.chay_thu_sua
```

Bài thử này kiểm ba việc: file sinh ra mở lại được, các lỗi tự sửa được phải
biến mất hết, và các lỗi cần người quyết định phải **còn nguyên** — máy không
được tự ý sửa những thứ đó. Trên `to-trinh-sai.docx`: 20 lỗi → còn 8, đúng bằng
số lỗi máy cố ý không đụng vào.

Thử riêng bảng vần tiếng Việt:

```bash
docker compose exec backend python -m tests.kiem_bang_van
```

Bảng vần là chỗ rủi ro nhất của bộ kiểm chính tả: **thiếu một vần là báo sai
mọi từ dùng vần đó**. Bài thử chạy trên một tập văn bản hành chính viết đúng và
yêu cầu không báo sai từ nào. Khi bổ sung từ vựng mới, thêm vào bài thử này
trước rồi mới sửa bảng vần.

---

## Hiện đã kiểm tra được những gì

**Nhóm A — Thể thức và kỹ thuật trình bày**

- Khổ giấy A4, bốn lề trang
- Phông chữ Times New Roman (gộp báo cáo, không liệt kê từng đoạn)
- Cỡ chữ và kiểu chữ theo **từng thành phần thể thức** — Quốc hiệu cỡ 12–13,
  tên loại văn bản 13–14, "Nơi nhận:" cỡ 12, các dòng nơi nhận cỡ 11…
- Giãn dòng, khoảng cách đoạn, thụt đầu dòng của phần nội dung
- Đánh số trang: có hay không, canh giữa, đặt ở lề trên, ẩn ở trang đầu
- Cấu trúc số ký hiệu theo Điều 8 và Phụ lục I, kèm nhận diện các lỗi thường gặp
- Cách ghi ngày tháng: trộn kiểu, thiếu số 0 đứng trước
- Trật tự căn cứ theo thang bậc hiệu lực pháp lý
- Nội dung không phải căn cứ pháp lý bị đưa vào phần "Căn cứ…"
- Cơ quan đã giải thể sau 01/7/2025
- Tên đơn vị khác lọt vào do sao chép mẫu

**Nhóm B — Chính tả và hành văn**

Năm tầng, xếp theo độ chắc chắn giảm dần:

| Tầng | Nội dung | Độ chắc chắn |
|---|---|---|
| 1 | Dấu câu và khoảng trắng: cách trước dấu phẩy, thiếu cách sau dấu, hai khoảng trắng liền, khoảng trắng thừa trong ngoặc | Tuyệt đối |
| 2 | Lặp từ liền nhau, trừ các từ tiếng Việt được phép lặp | Tuyệt đối |
| 3 | Thiếu dấu tiếng Việt, tra bảng: `quyet dinh` → `quyết định` | Cao |
| 4 | Danh từ riêng chưa viết hoa: `chính phủ` → `Chính phủ` | Cao |
| 5 | Âm tiết sai cấu trúc tiếng Việt: `sáchh`, `việcc`, `imob` | Cần người xác nhận |
| — | Cụm từ hành chính viết sai và lỗi thừa từ, theo từ điển cấu hình | Cao |

**Vì sao không dùng từ điển tra thẳng.** Từ điển tiếng Việt mã nguồn mở có chất
lượng không đều, và một từ đúng nhưng thiếu trong từ điển sẽ bị báo sai. Tiếng
Việt lại có đặc điểm rất thuận lợi: mỗi âm tiết viết rời, và cấu trúc âm tiết là
hữu hạn — khoảng 27 âm đầu và 170 vần, đều liệt kê được. Hệ thống tách âm tiết
thành *(âm đầu)(vần) + thanh điệu* rồi đối chiếu bảng, cộng thêm một quy tắc
chắc chắn: vần kết thúc bằng `p`, `t`, `c`, `ch` chỉ mang được thanh sắc hoặc
thanh nặng.

Cách này bắt được lỗi gõ thật mà không cần từ điển. Nó **không** bắt được âm
tiết hợp lệ nhưng sai ngữ cảnh — `đinh` là từ có thật nên `quy đinh` lọt qua
tầng 5; loại đó do bảng cụm từ ở tầng cuối xử lý.

Tầng 3 chạy trước tầng 5 và trả về các vùng đã bắt, để tầng 5 không báo trùng
cùng một chỗ.

**Nhóm C — Đối soát căn cứ pháp lý**

Bốn việc, tất cả đều chỉ báo khi có **bằng chứng dương tính** lấy từ dữ liệu:

| Bắt được gì | Lấy từ đâu |
|---|---|
| Viện dẫn văn bản đã bị bãi bỏ | [hieu_luc.yaml](backend/app/rules/hieu_luc.yaml) — do người tra, kèm điều khoản đã bãi bỏ nó |
| Viện dẫn cả bản cũ lẫn bản thay thế nó | cùng nguồn trên |
| Tên loại nói một đằng, số ký hiệu một nẻo | quy tắc, không cần dữ liệu |
| Ngày ban hành ghi lệch so với thật | kho văn bản pháp luật |

**Ranh giới tuyệt đối:** máy không tự kết luận một văn bản còn hay hết hiệu lực.
Không tra ra thì **im lặng**, không suy diễn — vì kho chỉ phủ một khoảng hẹp nên
"không tìm thấy" gần như luôn nghĩa là kho thiếu, chứ không phải văn bản không
tồn tại. Báo "không tìm thấy" trên một nghị định có thật là loại báo sai tệ nhất.

Chỉ lên tiếng khi kho **lẽ ra phải có** văn bản đó, tức thỏa cả hai: ngày ban
hành nằm trong khoảng kho phủ, **và** kho có thu thập loại văn bản đó. Thiếu vế
thứ hai là sinh ra một lớp báo nhầm — kho chỉ có nghị định và thông tư trung
ương, nên mọi quyết định của UBND tỉnh đều bị báo oan.

Danh mục hết hiệu lực có cờ `da_kiem_chung`. Mục nào văn thư **chưa xác nhận**
thì hệ thống vẫn báo nhưng hạ xuống mức "cần sửa" và **nói rõ trên màn hình** là
chưa được xác nhận. Đây là việc còn phải làm: văn thư rà từng mục rồi bật cờ.

**Nhóm D — Căn cứ pháp lý còn thiếu**

Hai tầng, mức chắc chắn khác hẳn nhau — đọc kết quả phải phân biệt được:

| Tầng | Bắt được gì | Mức báo |
|---|---|---|
| 1. Theo loại văn bản | Quyết định không có dòng "Căn cứ..." nào | nghiêm trọng |
| | Quyết định thiếu căn cứ về thẩm quyền | cần sửa |
| | Quyết định thiếu dòng "Theo đề nghị của" | cần sửa |
| 2. Theo lĩnh vực | Văn bản về đất đai mà chưa dẫn Luật Đất đai, về hộ tịch mà chưa dẫn Luật Hộ tịch… | **chỉ nhắc nhở** |

Tầng 1 suy ra được từ cấu trúc bắt buộc của loại văn bản nên dẫn được căn cứ quy
định. Tầng 2 **không phải quy định** — nó là kinh nghiệm nghiệp vụ ghi trong
[can_cu_toi_thieu.yaml](backend/app/rules/can_cu_toi_thieu.yaml), hiện phủ 11
lĩnh vực và **chưa được văn thư của phường xác nhận**.

**Ranh giới tuyệt đối:** thiếu trong bảng gợi ý **≠** văn bản sai. Một tờ trình
nhắc tới đất đai nhưng chỉ xin kinh phí đo đạc thì không cần viện dẫn Luật Đất
đai chút nào. Máy không đọc được ý định của người soạn, nên tầng 2 chỉ được phép
**nhắc**, luôn kèm cờ cần người xác nhận, và nói thẳng trong phần căn cứ rằng dữ
liệu chưa được xác nhận.

Sai lầm nguy hiểm nhất ở nhóm này không phải bỏ sót mà là **nhắc quá nhiều** —
người dùng thấy một loạt gợi ý sai trên văn bản họ biết chắc là đúng thì lần sau
họ bỏ qua luôn cả cảnh báo thật. Ba chốt chặn: phải đủ 2 từ khóa khác nhau mới
coi là thuộc lĩnh vực (hoặc 1 từ khóa nếu nằm ngay trong trích yếu); chỉ gợi ý
văn bản chưa được viện dẫn; cả văn bản nhắc tối đa 3 dòng, ưu tiên lĩnh vực khớp
mạnh nhất. Văn bản không có phần căn cứ và không thuộc loại bắt buộc có căn cứ —
báo cáo, biên bản, giấy mời — thì **im lặng hoàn toàn**.

Không lỗi nào của Nhóm D tự sửa được: thêm một căn cứ pháp lý là quyết định
nghiệp vụ, máy không có quyền viết hộ.

**Nhóm E — Dấu độ mật và dữ liệu cá nhân**

Vì hệ thống không gửi gì ra ngoài, nhóm này không còn vai trò chặn dữ liệu rời
khỏi máy. Vai trò mới là **nhắc người soạn thảo** trước khi họ gửi văn bản đi
nơi khác hoặc đăng lên cổng thông tin: dấu chỉ độ mật, số căn cước, số tài
khoản ngân hàng, số điện thoại, thư điện tử, ngày sinh, mã số thuế.

Chống báo nhầm bằng hai mức tin cậy: dãy số nằm gần từ khóa ngữ cảnh
("số căn cước", "số tài khoản") thì gần như chắc chắn đúng; dãy số trơ trọi thì
hạ xuống mức nhắc nhở kèm cờ cần người xác nhận, hoặc bỏ qua hẳn. Giá trị hiển
thị trong báo cáo cũng được che bớt, vì bản thân báo cáo có thể bị chụp màn hình
gửi cho người khác.

## Xem lại văn bản và đối chiếu với mẫu

Sau khi tải văn bản lên, màn hình có ba thẻ:

| Thẻ | Nội dung |
|---|---|
| **Lỗi phát hiện** | Danh sách lỗi như trước |
| **Xem văn bản** | Dựng lại văn bản trên màn hình, nhãn thành phần thể thức ở lề trái, lỗi hiện ngay dưới đoạn có lỗi |
| **Đối chiếu với mẫu** | Bảng hai cột: bên trái là văn bản của người dùng, bên phải là mẫu theo quy định |

**Vì sao đối chiếu theo thành phần chứ không so từng dòng chữ.** Cách hiển nhiên
là đem văn bản so chữ với một văn bản mẫu rồi tô đỏ chỗ khác nhau. Ở đây cách đó
gần như vô dụng: nội dung một tờ trình của phường **vốn phải khác** nội dung tờ
trình mẫu. So chữ thì dòng nào cũng khác, người đọc nhận về một màn hình đỏ rực
không rút ra được gì.

Nên bảng đối chiếu so theo **thành phần thể thức**, trả lời đúng ba câu người
soạn thảo cần: thiếu thành phần nào, thành phần nào đặt sai chỗ, thành phần nào
trình bày khác quy định.

Bố cục mẫu nằm ở [mau_van_ban.yaml](backend/app/rules/mau_van_ban.yaml) — hiện có
sáu loại: tờ trình, báo cáo, công văn, kế hoạch, thông báo, quyết định cá biệt.
Thêm loại mới chỉ cần thêm một mục vào file đó, không đụng tới mã nguồn.

Phân công giữa hai file cấu hình, cố ý không chép lẫn sang nhau:

- `mau_van_ban.yaml` — loại văn bản này gồm thành phần nào, thứ tự ra sao
- `nd30.yaml` — mỗi thành phần trình bày thế nào (phông, cỡ, đậm, căn lề)

Loại văn bản do máy đoán từ dòng tên loại. **Không đoán được thì máy nói thẳng
là không đoán được** và mời người dùng chọn, chứ không đoán bừa — chọn nhầm mẫu
thì cả bảng sai theo mà người dùng không hiểu vì sao. Công văn là trường hợp
riêng: nó *không có* tên loại, nên nhận diện bằng trích yếu dạng "V/v".

Nhóm F không tự sinh lỗi mới. Các khác biệt về trình bày đã do Nhóm A báo rồi; ở
bảng đối chiếu chỉ nhắc lại cho liền mạch. Báo hai lần cùng một lỗi ở hai chỗ là
làm người dùng đếm nhầm số lỗi.

## Xuất file đã sửa

Nút **Tải file đã sửa** sinh ra bản `.docx` đã chuẩn hóa, mặc định bật chế độ
theo dõi thay đổi của Word — mở file ra là thấy từng chỗ đã sửa, bấm chuột phải
để chấp nhận hoặc từ chối từng cái.

Ranh giới phân loại là phần quan trọng nhất của tính năng này:

| Máy tự sửa | Máy cố ý KHÔNG sửa |
|---|---|
| Khổ giấy, bốn lề trang | Số và ký hiệu văn bản |
| Phông chữ, cỡ chữ theo thành phần | Thứ tự các căn cứ pháp lý |
| In đậm, in nghiêng theo thành phần | Nội dung không phải căn cứ bị đưa vào phần Căn cứ |
| Giãn dòng, cách đoạn, thụt đầu dòng | Tên đơn vị khác lọt vào văn bản |
| Số 0 đứng trước ngày và tháng | Cơ quan đã giải thể |
| Cụm từ cố định viết sai, lỗi thừa từ | Đánh số trang |
| Dấu câu và khoảng trắng | Từ nghi viết sai ở tầng âm tiết |

Nguyên tắc: chỉ sửa những gì có **đáp án duy nhất** và không đụng tới ý nghĩa.
Số ký hiệu hay tên cơ quan mà máy sửa hộ là làm hỏng văn bản mà người dùng
không biết. Danh sách việc còn phải làm tay hiện ngay cạnh nút tải về.

## Ghi nhận phản hồi

Mỗi cảnh báo có hai nút **Đúng** / **Báo nhầm**. Phản hồi ghi vào
`data/phan-hoi/phan-hoi-YYYY-MM.jsonl` — mỗi dòng một bản ghi, mở bằng công cụ
nào cũng đọc được.

Dùng vào ba việc: chỉnh bộ quy tắc cho bớt báo nhầm (dùng được ngay), thống kê
cho lãnh đạo biết bộ phận nào hay mắc lỗi gì, và giữ cửa mở cho việc huấn luyện
mô hình nhỏ chạy nội bộ về sau nếu phường cần.

```bash
curl http://localhost:8000/api/thong-ke-phan-hoi
```

Trường `cac_quy_tac_hay_bao_nham` chính là danh sách việc cần làm: quy tắc nào
bị báo nhầm nhiều thì nới hoặc bỏ trong file cấu hình.

## Chưa làm — theo lộ trình

| Giai đoạn | Nội dung |
|---|---|
| 3 | Kho văn bản pháp luật và bộ thu thập tự động; đối soát hiệu lực căn cứ; nhận dạng ký tự cho bản scan; tách hồ sơ gộp chung |
| 4 | Kiểm tra số liệu và bảng biểu; so sánh với chính bản gốc đã ban hành; trình tạo văn bản theo mẫu |

Việc còn phải làm mà **chỉ người ở phường làm được**, không phải việc lập trình:

| Việc | Vì sao máy không làm thay được |
|---|---|
| Rà [hieu_luc.yaml](backend/app/rules/hieu_luc.yaml), bật cờ `da_kiem_chung` | Hiệu lực văn bản là dữ liệu có ngày tháng, phải đối chiếu bản gốc |
| Rà [can_cu_toi_thieu.yaml](backend/app/rules/can_cu_toi_thieu.yaml), mở rộng theo loại việc thật của phường | Bảng hiện tại là 11 lĩnh vực chung; loại việc cụ thể chỉ văn thư có kinh nghiệm mới liệt kê đủ |
| Xin phép Bộ Tư pháp dùng vbpl.vn | Đây là nguồn duy nhất công bố trạng thái hiệu lực; trang này chặn truy cập tự động và **chúng ta tôn trọng việc đó** |
| Chọn máy nào ở phường làm máy chủ chạy thường trực | Quyết định hạ tầng |
| Gom 50–100 văn bản thật của phường để hiệu chỉnh | Đây là đầu vào có giá trị nhất còn thiếu |

**Giai đoạn 2 đã hoàn thành.**

Giao diện luôn hiển thị rõ mục nào đã kiểm và mục nào chưa, để người dùng không
tưởng nhầm là văn bản đã được soát toàn diện.

---

## Cấu trúc mã nguồn

```
backend/
  app/
    main.py                    API FastAPI
    service.py                 Điều phối một lượt kiểm tra và một lượt sửa
    models.py                  Cấu trúc báo cáo và lỗi
    phan_hoi.py                Ghi và tổng hợp phản hồi đúng/sai
    docs/
      docx_reader.py           Đọc OOXML, giải kế thừa định dạng
      components.py            Nhận diện thành phần thể thức
      docx_fixer.py            Sinh bản đã sửa, kèm dấu vết theo dõi thay đổi
      ooxml_utils.py           Thao tác XML đúng thứ tự thẻ theo lược đồ
      tieng_viet.py            Tách âm tiết, thanh điệu, kiểm cấu trúc
    checkers/
      nhom_a.py                Kiểm tra thể thức
      so_ky_hieu_can_cu.py     Số ký hiệu, ngày tháng, căn cứ, cơ quan
      nhom_b.py                Chính tả, dấu câu, viết hoa
      nhom_c.py                Đối soát căn cứ pháp lý với kho
      nhom_d.py                Căn cứ còn thiếu theo loại văn bản và lĩnh vực
      nhom_e.py                Dấu độ mật và dữ liệu cá nhân
      nhom_f.py                Đối chiếu bố cục với mẫu theo loại văn bản
    xuat/
      bang_so_sanh.py          Sinh bảng so sánh ra file Word
    kho/
      lich_su.py               Bản ghi văn bản pháp luật, gộp ký tự đồng tự
      thu_thap_chinhphu.py     Thu thập danh mục từ vanban.chinhphu.vn
      tra_cuu.py               Bóc trích dẫn khỏi dòng căn cứ và tra kho
    rules/
      nd30.yaml                Bộ quy tắc thể thức  ← sửa ở đây khi quy định đổi
      don_vi.yaml              Cấu hình riêng của phường
      nhay_cam.yaml            Mẫu nhận diện độ mật và dữ liệu cá nhân
      chinh_ta.yaml            Bảng vần, quy tắc dấu câu, bảng thiếu dấu
      mau_van_ban.yaml         Bố cục mẫu của từng loại văn bản
      hieu_luc.yaml            Danh mục hết hiệu lực  ← văn thư rà và bật cờ
      can_cu_toi_thieu.yaml    Căn cứ tối thiểu theo loại và lĩnh vực  ← nt
      loader.py
  tests/
    tao_van_ban_thu.py         Sinh văn bản mẫu để thử
    chay_thu.py                Chạy kiểm tra và in báo cáo
    chay_thu_sua.py            Thử bộ sửa file
    chay_thu_doi_chieu.py      Thử đối chiếu bố cục với mẫu
    chay_thu_can_cu.py         Thử đối soát căn cứ với kho
    chay_thu_can_cu_thieu.py   Thử phát hiện căn cứ còn thiếu
    kiem_bang_van.py           Thử bảng vần, không được báo sai từ nào

frontend/
  app/
    page.tsx                   Màn hình tải file, xem báo cáo, tải bản đã sửa
    globals.css                Bảng màu và kiểu dáng
    types.ts                   Cấu trúc dữ liệu khớp với backend
```

### Ba file cấu hình quan trọng nhất

Bộ quy tắc **không viết cứng trong mã nguồn**. Khi quy định thay đổi hoặc cần
điều chỉnh cho sát thực tế địa phương, chỉ cần sửa ba file YAML:

- `backend/app/rules/nd30.yaml` — quy tắc thể thức, cỡ chữ từng thành phần,
  mẫu số ký hiệu, thang bậc căn cứ, từ điển cụm từ. Viết bằng tiếng Việt để
  cán bộ văn thư đọc và sửa được.
- `backend/app/rules/don_vi.yaml` — tên đơn vị, danh mục cơ quan đã giải thể,
  danh sách phường xã khác, từ điển riêng của địa phương.
- `backend/app/rules/nhay_cam.yaml` — mẫu nhận diện dấu độ mật và dữ liệu
  cá nhân, kèm từ khóa ngữ cảnh để giảm báo nhầm.
- `backend/app/rules/chinh_ta.yaml` — bảng âm đầu và bảng vần tiếng Việt,
  quy tắc dấu câu, bảng tra thiếu dấu, danh sách từ nước ngoài bỏ qua.

> **Cảnh báo khi sửa `chinh_ta.yaml`:** mọi mục trong `am_dau` và `van` phải đặt
> trong nháy đơn. Không đặt nháy thì YAML hiểu `on`, `no`, `off` là giá trị
> đúng/sai chứ không phải chuỗi, và bộ kiểm tra hỏng ngay. Sửa xong chạy
> `python -m tests.kiem_bang_van` để chắc chắn không báo sai từ nào.

Sau khi sửa, nạp lại mà không cần khởi động lại máy chủ:

```bash
curl -X POST http://localhost:8000/api/nap-lai-cau-hinh
```

---

## Nguyên tắc bắt buộc khi phát triển tiếp

1. **Không gọi dịch vụ AI trả phí, và không gửi bất cứ gì ra ngoài.** Kể cả dữ
   liệu đo đạc của thư viện — Next.js telemetry đã bị tắt trong Dockerfile và
   docker-compose. Một cam kết "dữ liệu không rời khỏi phường" mà để lọt
   telemetry thì không còn là cam kết.
2. **Không cho mô hình tự phán về hiệu lực pháp lý.** Mọi kết luận về hiệu lực
   phải xuất phát từ dữ liệu tra cứu được, kèm nguồn và ngày cập nhật.
   Không tra được thì trả lời "chưa xác định, đề nghị kiểm tra thủ công".
3. **Mỗi lỗi phải kèm căn cứ quy định.** Công chức cần biết mình sai theo điều nào
   để giải thích lại với cấp trên.
4. **Quy tắc thể thức lưu ở file cấu hình**, không hardcode.
5. **Thay bộ phân loại bằng ô chọn ở đâu có thể.** Đúng tuyệt đối, không tốn gì.
6. **Gộp các lỗi giống nhau.** Một văn bản sai phông mặc định phải ra một dòng
   cảnh báo kèm số lượng, không phải hai trăm dòng giống hệt nhau.
7. **Chỉ tự sửa những gì có đáp án duy nhất.** Cái gì cần người quyết định thì
   để nguyên và nói rõ tại sao không sửa.
8. **So khớp cụm từ phải có ranh giới từ.** Không có nó thì "căn cư" khớp vào
   giữa "căn cước" và hệ thống báo lỗi chính tả trên một từ hoàn toàn đúng —
   lỗi này đã gặp thật khi chạy thử.
9. **Đọc `w:r` phải đi qua `cac_run_trong_doan`, không dùng `findall`.**
   `findall` chỉ lấy con trực tiếp nên bỏ sót chữ nằm trong siêu liên kết
   (`w:hyperlink`) và trong thẻ theo dõi thay đổi (`w:ins`). Bỏ sót thì đoạn văn
   đọc ra bị thiếu chữ, kéo theo báo nhầm hàng loạt về khoảng trắng đôi và chữ
   thường sau dấu chấm. Chữ trong `w:del` thì phải bỏ, vì đã bị xóa.
10. **Thay chữ phải giữ kiểu viết hoa của chỗ cũ.** Dò cụm từ chạy không phân
    biệt hoa thường, còn chuỗi thay thế trong cấu hình viết thường — không xử lý
    thì "Kính đề nghị quý cấp" đứng đầu câu bị hạ thành "kính đề nghị", tức là
    máy vừa sửa một lỗi vừa tạo ra một lỗi mới.
11. **Sửa xong phải kiểm lại được.** Bài thử `chay_thu_sua` chạy kiểm tra trên
    chính file vừa sửa. Cả hai lỗi số 9 và số 10 đều do bài thử này phát hiện,
    không phải do đọc mã nguồn.
12. **So khớp mã định danh phải gộp ký tự đồng tự trước.** Ký tự Kirin và Hy Lạp
    nhìn giống hệt chữ Latin. Thu thập 240 nghị định từ cổng vanban.chinhphu.vn
    thì 14 bản (6%) có số ký hiệu chứa ký tự Kirin. Mọi chỗ so khớp số ký hiệu
    phải đi qua `gop_dong_tu`, nếu không sẽ báo "không tìm thấy văn bản" trên
    một căn cứ có thật, mà người dùng nhìn màn hình thấy chuỗi hoàn toàn đúng.
13. **Bộ sửa chỉ được đụng đúng phạm vi bộ kiểm tra đã báo.** Quy tắc `KY_TU_LA`
    chỉ soi số ký hiệu và căn cứ, nên bộ sửa cũng chỉ sửa đúng hai thành phần đó.
    Sửa chỗ không có dòng nào giải thích là mất lòng tin ngay.
14. **Thư mục `tests` phải được gắn vào container.** Thiếu dòng mount trong
    `docker-compose.yml` thì sửa bài thử xong chạy vẫn ra kết quả cũ, không báo
    lỗi gì cả — đã mất công dò một lần.

---

## Kho văn bản pháp luật

Nguồn đã khảo sát, kèm kết quả thật:

| Nguồn | Trạng thái | Có trạng thái hiệu lực? |
|---|---|---|
| `vbpl.vn` (Bộ Tư pháp) | **Chặn truy cập tự động (HTTP 403)** | Có — nhưng không lấy được |
| `vanban.chinhphu.vn` | Mở, `robots.txt` ghi `Allow: /` | **Không** |
| `congbao.chinhphu.vn` | Mở | Chưa khảo sát kỹ |
| `phapdien.moj.gov.vn` | Mở | Gián tiếp (chỉ chứa quy phạm còn hiệu lực) |
| `quangninh.gov.vn` | Mở, chưa tìm được trang danh mục văn bản | — |

`vbpl.vn` chặn bot. **Ta tôn trọng việc chặn đó và không tìm cách lách.** Muốn
dùng thì phải liên hệ xin phép Bộ Tư pháp.

Vì vậy kho hiện tại trả lời được câu *"văn bản này có thật không, số ký hiệu và
ngày có khớp không"*, nhưng **chưa** trả lời được *"còn hiệu lực không"*. Mọi bản
ghi mang trạng thái `chưa xác định` — cố ý, theo nguyên tắc số 2.

Chạy thu thập:

```bash
docker compose exec backend python -m app.kho.thu_thap_chinhphu --so-trang 20
docker compose exec backend python -m app.kho.thu_thap_chinhphu --so-trang 20 --chi-tiet
```

Bộ thu thập tự giới hạn 1 lượt gọi/giây, khai báo danh tính thật trong
User-Agent, dừng hẳn khi gặp HTTP 429/503, và ghi kho sau mỗi trang để chạy
tiếp được. Nó cũng có chốt chặn: nếu trang sau trùng hệt trang trước thì dừng,
vì đó là dấu hiệu phân trang hỏng im lặng — máy chủ vẫn trả HTTP 200 kèm trang
cũ khi ta gửi thiếu trường ẩn.

---

## Phát triển không dùng Docker

Cần Python 3.12. Máy hiện cài 3.14, nhiều thư viện xử lý tài liệu chưa hỗ trợ,
nên khuyến nghị chạy trong Docker. Nếu vẫn muốn chạy thẳng:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
cd backend
../.venv/Scripts/python.exe -m uvicorn app.main:app --reload
```

Riêng việc đọc file `.doc` đời cũ cần LibreOffice cài trên máy.
