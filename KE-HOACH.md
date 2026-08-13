# Trợ lý kiểm tra văn bản hành chính — Phường Đông Triều

Bản kế hoạch rút gọn dùng làm tài liệu tham chiếu khi lập trình.
Bản đầy đủ có bảng biểu: xem Artifact đã xuất bản.

- Ngày lập: 11/8/2026
- Trạng thái: chờ duyệt trước khi bắt đầu code

---

## 1. Mục tiêu

Webapp cho công chức phường tải văn bản (.docx/.pdf) lên, nhận về:

1. Lỗi thể thức theo Nghị định 30/2020/NĐ-CP
2. Lỗi chính tả và hành văn hành chính
3. Kết quả đối soát hiệu lực của từng căn cứ pháp lý được viện dẫn
4. Cảnh báo từ khóa nhạy cảm / dữ liệu cá nhân / dấu độ mật
5. File .docx đã sửa để tải về

## 2. Bốn bổ sung so với ý tưởng ban đầu

1. **Tách kiểm tra thể thức ra khỏi AI** — font, cỡ chữ, lề, giãn dòng, số trang
   nằm sẵn trong OOXML của file .docx. Đọc bằng code → chính xác 100%, không ảo giác.
   Chỉ dùng LLM cho phần cần hiểu ngữ nghĩa.
2. **Xuất file .docx đã sửa** (kèm track changes), không chỉ liệt kê lỗi.
3. **Báo cả căn cứ còn THIẾU**, không chỉ căn cứ sai — theo loại việc.
4. **Cảnh báo bộ máy chính quyền 2 cấp** (từ 01/7/2025 bỏ cấp huyện) — phát hiện
   tham chiếu tới cơ quan đã giải thể, hoặc tên đơn vị khác lọt vào do copy mẫu.

## 3. Sáu nhóm kiểm tra

| Nhóm | Nội dung | Kỹ thuật |
|------|----------|----------|
| A | Thể thức & kỹ thuật trình bày (NĐ 30/2020) | Đọc OOXML, không dùng LLM |
| B | Chính tả & hành văn hành chính | Từ điển + LLM + whitelist thuật ngữ |
| C | Đối soát hiệu lực căn cứ pháp lý | RAG + CSDL văn bản, bắt buộc dẫn nguồn |
| D | Gợi ý căn cứ còn thiếu theo loại việc | Rule + RAG |
| E | Từ khóa nhạy cảm, độ mật, dữ liệu cá nhân | Chạy on-prem TRƯỚC mọi thao tác khác |
| F | So sánh với bản gốc / mẫu chuẩn (Phụ lục III) | Diff |

### Chi tiết nhóm A — các mục kiểm tra

- Phông Times New Roman; cỡ chữ theo từng thành phần thể thức
- Khổ A4; lề trên/dưới 20–25mm, trái 30–35mm, phải 15–20mm
- Giãn dòng, khoảng cách đoạn, canh lề, thụt đầu dòng
- Đánh số trang: từ số 1, canh giữa, ẩn ở trang đầu
- Viết hoa theo Phụ lục II; ngày tháng có số 0 đứng trước
- Cấu trúc số/ký hiệu văn bản theo Điều 8 + Phụ lục I

## 3b. Định dạng đầu vào

Nguyên tắc: **chỉ .docx gốc mới kiểm tra được đầy đủ thể thức** (font/lề/giãn dòng
nằm trong OOXML). Bản scan mất hết metadata đó. Chính tả và đối soát căn cứ thì
làm được với mọi định dạng.

| Định dạng | A Thể thức | B Chính tả | C,D Căn cứ | E Nhạy cảm | F So sánh |
|---|---|---|---|---|---|
| `.docx` | Đầy đủ | Đầy đủ | Đầy đủ | Đầy đủ | Đầy đủ |
| `.doc` (97–2003) | Sau chuyển đổi | Đầy đủ | Đầy đủ | Đầy đủ | Đầy đủ |
| `.xlsx` / `.xls` | Không áp dụng | Một phần | Đầy đủ | Đầy đủ | Đầy đủ |
| PDF có lớp text | Phần lớn | Đầy đủ | Đầy đủ | Đầy đủ | Đầy đủ |
| PDF scan / ảnh | Hạn chế | Có sai số OCR | Đầy đủ | Đầy đủ | Một phần |

**Xử lý theo định dạng**

- `.doc` → convert bằng LibreOffice headless (`soffice --headless --convert-to docx`).
  Chuyển đổi có thể lệch lề/giãn dòng → gắn cờ "đã qua chuyển đổi" vào báo cáo.
- Excel: NĐ30 không quy định thể thức bảng tính. Kiểm tra: tổng cộng vs các dòng,
  merge cell làm hỏng công thức, dòng ẩn không vào tổng, định dạng số không nhất quán,
  **đối chiếu chéo số liệu bảng vs thân tờ trình**.
- PDF text: pdfplumber đọc được font + size (PDF nhúng), đo lề bằng tọa độ.
  Không biết được line-spacing rule đã đặt trong Word.
- PDF scan: vẫn đo được lề bằng pixel, kiểm tra vị trí Quốc hiệu/tiêu ngữ/dấu/chữ ký.

**Hai giới hạn phải nói rõ với người dùng**

1. **Lỗi OCR trông giống hệt lỗi chính tả.** VietOCR ~95–98% với scan sạch, sai
   nhiều nhất ở dấu thanh. → Khi nguồn là OCR: hạ toàn bộ cảnh báo chính tả xuống
   mức "cần người xác nhận", hiển thị ảnh gốc cạnh text, chỉ báo lỗi khi
   OCR confidence cao mà từ vẫn sai.
2. **Chữ viết tay gần như không đọc được.** Đơn công dân điền tay: chỉ đọc được
   phần in sẵn của biểu mẫu, phần điền tay vẫn phải nhập tay.

## 3c. Tách hồ sơ gộp chung

Ba tình huống: (1) scan hàng loạt vài chục tờ đơn thành 1 PDF; (2) bộ hồ sơ
tờ trình + dự toán + báo giá + biên bản gộp chung; (3) file Word nhiều biểu mẫu
nối tiếp nhau.

**Bốn tầng, rẻ trước đắt sau:**

| Tầng | Cách làm | Chi phí |
|---|---|---|
| 1 | Dấu hiệu cấu trúc: **Quốc hiệu + tiêu ngữ đầu trang = dấu hiệu vàng**; tên loại VB in hoa giữa trang; số ký hiệu mới; số trang về 1; page/section break trong .docx | 0 |
| 2 | Đặc trưng hình ảnh (scan): trang trắng phân cách; đổi khổ/hướng giấy; dấu đỏ + chữ ký cuối trang; độ nghiêng & nền scan khác nhau | 0 |
| 3 | LLM: chỉ chạy ở ranh giới tầng 1–2 không chắc. Cho 2 trang liền kề, hỏi "trang sau có mở đầu VB mới không". Dùng model rẻ | Không đáng kể |
| 4 | **Người xác nhận (bắt buộc)**: thumbnail các trang + vạch phân cách đề xuất, kéo thả chỉnh | — |

**Sau khi tách:**

- Phân loại VB con (đơn / tờ trình / biên bản / phiếu / báo giá / quyết định),
  áp bộ quy tắc riêng từng loại — đơn công dân KHÔNG áp thể thức NĐ30
- Kiểm tra tính đủ bộ hồ sơ theo loại việc → báo thiếu thành phần
- Trích xuất trường từ đơn (họ tên, ngày sinh, CCCD, địa chỉ, nội dung đề nghị)
  → xuất Excel danh sách. 50 tờ đơn → 50 file riêng + 1 bảng tổng hợp
- Nhóm E chạy chặt hơn ở đây (đơn công dân dày đặc PII)

**Độ chính xác dự kiến:** 90–97% với scan sạch có Quốc hiệu rõ; thấp hơn nhiều với
photocopy mờ / scan nghiêng / đơn không có Quốc hiệu → tầng 4 là bắt buộc.

## 4. Lỗi phát hiện được trên văn bản mẫu (dùng làm test case)

| Chỗ có vấn đề | Nhận định | Mức |
|---|---|---|
| `10/QĐ-2026/QĐ-TTg` | Số ký hiệu sai cấu trúc, lặp "QĐ", năm sai vị trí. Đúng: `10/2026/QĐ-TTg` | Nghiêm trọng |
| `ngày 25 tháng 11 năm 2025` vs `ngày 14/6/2025` | Trộn 2 kiểu ghi ngày trong cùng văn bản | Cần sửa |
| `QĐ 2136/QĐ-UBND ... UBND phường Yên Tử` | Thiếu chữ "của"; tham chiếu quyết định ngân sách của **phường khác** → copy mẫu quên sửa | Nghiêm trọng |
| `Căn cứ báo giá ngày 10/5/2026` | Báo giá không phải căn cứ pháp lý; và đã quá 3 tháng → hết hạn chào giá | Nghiêm trọng |
| `Công ty ... imob` | Tên riêng viết thường, sai Phụ lục II | Cần sửa |
| `sửa đổi bổ sung` | Thiếu dấu phẩy: "sửa đổi, bổ sung" | Nhắc nhở |
| Trật tự căn cứ | Không theo thang bậc hiệu lực pháp lý | Cần sửa |

Thang bậc đúng: Luật → NQ Quốc hội → Nghị định → QĐ Thủ tướng → Thông tư →
NQ HĐND tỉnh → QĐ UBND.

## 5. Kiến trúc

| Lớp | Lựa chọn | Ghi chú |
|---|---|---|
| Frontend | Next.js 15 + TypeScript + Tailwind | Toàn bộ tiếng Việt |
| Backend | Python 3.12 (Docker) + FastAPI | KHÔNG dùng Python 3.14 của máy — thư viện docx chưa hỗ trợ |
| Đọc .docx | python-docx + parse XML trực tiếp | Lấy sectPr / rPr / pPr |
| Đọc PDF | pdfplumber; VietOCR hoặc Tesseract cho scan | |
| CSDL | PostgreSQL 16 (đã cài, đang chạy) | pg_trgm + unaccent đã có sẵn |
| Vector | pgvector (**chưa cài**) hoặc Qdrant qua Docker | Chunk theo Điều/Khoản |
| LLM | `claude-opus-5` qua **lớp trung gian thay thế được** | Prompt caching TTL 1h cho bộ quy tắc NĐ30. Xem mục 5b |
| Hàng đợi | Redis + RQ | File lớn xử lý nền |
| Auth | Tài khoản nội bộ, phân quyền theo bộ phận | Ghi log đầy đủ |

### Hình thức triển khai: webapp chạy trong LAN phường

Đây là **ứng dụng**, không phải trang thông tin: kéo file vào, theo dõi tiến trình,
bấm vào lỗi để nhảy tới vị trí, kéo thả vạch phân cách khi tách hồ sơ, bấm đúng/sai
trên từng cảnh báo. Câu hỏi thật là người dùng *tiếp cận bằng cách nào*:

| Hình thức | Ưu | Nhược |
|---|---|---|
| **Webapp trong LAN** ✅ | Không cài gì trên máy user, chỉ cần trình duyệt. Update 1 chỗ → tất cả có ngay. Chạy được máy cũ. Dữ liệu tập trung, dễ backup + phân quyền | Cần 1 máy bật thường xuyên. Máy hỏng → cả phường dừng (khắc phục bằng backup) |
| Desktop app cài từng máy | Không phụ thuộc server | Cài + update thủ công vài chục máy. Kho VB pháp luật phải nhân bản hoặc **vẫn cần server** → không bỏ được server mà thêm việc |
| Word add-in | Kiểm tra ngay lúc soạn, tiện nhất | Vẫn cần đúng server đó phía sau — chỉ đổi chỗ đặt UI. Vướng: bản Office mỗi máy một khác, máy dùng bản không chính thống, chính sách chặn add-in chưa ký số. **Làm sau, là mặt tiền thứ 2, không thay thế** |

**Chi tiết triển khai (nhỏ nhưng ảnh hưởng trực tiếp tới tỷ lệ người chịu dùng):**

- Chỉ chạy trong LAN, **không mở ra internet**. Địa chỉ nội bộ dễ nhớ qua DNS nội bộ.
  Không cần domain, không cần SSL công cộng, giảm hẳn attack surface.
- **Tạo shortcut trên desktop** (PWA) để công chức bấm vào như phần mềm bình thường,
  không phải mở trình duyệt gõ địa chỉ. Kỹ thuật vẫn là webapp.
- **Vẫn chạy khi mất internet** — LAN không phụ thuộc đường truyền ra ngoài. Chỉ
  crawler cập nhật CSDL pháp luật cần mạng, chạy theo lịch đêm.
- **Server không cần đầu tư.** Quy mô 1 phường ~10–20 user thường xuyên → 1 máy để
  bàn cấu hình khá là đủ. Nên dùng chính máy đang chạy PostgreSQL.
  **Điều kiện: máy đó phải bật liên tục trong giờ làm việc + có lịch backup.**
- Giao diện ưu tiên desktop, vẫn responsive để lãnh đạo mở báo cáo trên điện thoại.
- Lưu ý kiểm tra trình duyệt cũ trên máy cơ quan khi build.

### Môi trường đã khảo sát trên máy

- Node.js v24.18.0, npm 12.0.1
- Python 3.14.6 (khuyến nghị dùng 3.12 trong Docker thay thế)
- Docker 29.6.1
- PostgreSQL 16.14 — service `postgresql-x64-16` đang chạy
- Extension có sẵn: `pg_trgm` 1.6, `unaccent` 1.1 — **chưa có `vector`**
- Git 2.55.0

## 5b. Chiến lược mô hình — KHÔNG dùng LLM trả phí

> **Quyết định đã chốt: chi phí vận hành 0đ. Không gọi API AI bên ngoài.**

### Nguyên tắc nền: kiểm tra là bài toán tra cứu, không phải bài toán AI

~85–90% số lỗi phát hiện được đến từ code thuần + tra CSDL.

| Nhóm | Cách làm chính | Cần LLM? |
|---|---|---|
| A Thể thức | Đọc OOXML | Không |
| C Hiệu lực | Tra CSDL + đối chiếu ngày. Trích tên VB bằng **regex** — cấu trúc `số/năm/loại-cơ quan` đã được chính NĐ30 chuẩn hóa. Câu "Căn cứ..." không khớp mẫu → cảnh báo (vốn cũng là lỗi cần báo) | Không |
| D Căn cứ thiếu | Rule table theo loại việc. **Loại việc cho user chọn dropdown** thay vì đoán → bỏ hẳn nhu cầu classifier | Không |
| E Nhạy cảm/PII | Regex (CCCD 12 số, SĐT, STK, ngày sinh) + từ điển từ khóa mật + danh sách họ VN | Không |
| F So sánh | Diff | Không |
| B Chính tả | Từ điển tiếng Việt mã nguồn mở (Hunspell vi_VN) + underthesea/pyvi + whitelist thuật ngữ. Lỗi lặp từ, thiếu phẩy trong cụm cố định, viết hoa sai = rule | Không |
| B Hành văn | Câu tối nghĩa/lủng củng khi mọi từ đều đúng chính tả | **Có — đây là phần bị mất** |

**BẪY LỚN NHẤT — không được huấn luyện model để "nhớ" hiệu lực văn bản.**
Hiệu lực là *dữ liệu có ngày tháng*, không phải kiến thức. Model train hôm nay
không biết nghị định tháng sau nhưng vẫn trả lời tự tin và sai. Nhóm C/D luôn
phải tra CSDL.

### 5 bộ dữ liệu tham chiếu cần chuẩn bị — 70% khối lượng công việc

"Có dữ liệu sẵn thì việc còn lại chỉ là kiểm tra" — đúng. Nhưng chuẩn bị dữ liệu
mới là phần nặng. Bỏ LLM không làm dự án nhỏ đi, chỉ làm hóa đơn = 0.

| # | Bộ dữ liệu | Ai làm — bao lâu |
|---|---|---|
| 1 | Bộ quy tắc thể thức NĐ30 (font/cỡ từng thành phần, lề, giãn dòng, số trang, mẫu số ký hiệu, viết hoa PL II, ngày tháng) → file config | Viết từ nghị định. ~1 tuần, vài trăm dòng config |
| 2 | Kho VB pháp luật + trạng thái hiệu lực (số ký hiệu, ngày BH, ngày HL, ngày hết HL, VB thay thế, hết HL toàn bộ/một phần) | Crawler từ CSDL Bộ Tư pháp. **Nặng nhất — 3–4 tuần**, sau đó tự động |
| 3 | Bảng căn cứ tối thiểu theo loại việc (20–40 loại việc cấp phường) | **KHÔNG tự động hóa được. Cần công chức văn thư ngồi cùng 2–3 buổi** |
| 4 | Danh mục cơ quan đã giải thể/đổi tên sau 01/7/2025 + cơ quan thay thế | Lập tay từ QĐ sắp xếp. 1–2 ngày |
| 5 | Từ điển tiếng Việt + thuật ngữ hành chính + địa danh địa phương | Có sẵn miễn phí, bổ sung dần qua feedback |

Bộ 2 = nặng nhất về kỹ thuật. Bộ 3 = **duy nhất bắt buộc có người của phường**,
và tạo giá trị nghiệp vụ cao nhất.

### Cái mất

Chỉ một loại: **diễn đạt lủng củng khi mọi từ đều đúng chính tả.**
VD: "kính đề nghị quý cấp xem xét cho phép được triển khai thực hiện" — thừa từ,
sai văn phong, nhưng không sai chính tả cũng không sai thể thức.
Ước tính ~10–15% tổng số góp ý. Cũng là loại ít cấp thiết nhất và dễ gây khó
chịu nhất khi báo nhầm.

### Cái được (ngoài tiền)

1. **Bảo mật gần như biến mất khỏi danh sách rủi ro** — không gì rời khỏi máy
   phường → không cần mask PII, không cần chặn cứng VB mật. VB mật xử lý bình thường.
2. **Kết quả tất định** — cùng VB → cùng kết quả, mọi lúc. Mỗi cảnh báo dẫn được
   đúng điều khoản. Không có chuyện "hôm nay báo, hôm qua không báo".
3. **Không có hallucination** — rủi ro số 1 bị loại ở gốc chứ không phải kiểm soát
   bằng quy trình.
4. **Chạy được offline**, nhanh hơn nhiều (ms thay vì vài giây).
5. **Không phụ thuộc nhà cung cấp** — không lo đổi giá/chính sách/ngừng dịch vụ.

### Phân biệt 2 loại dữ liệu (hay bị lẫn)

- **Dữ liệu tham chiếu** = 5 bộ trên. Bắt buộc. Có xong là chạy được. Không liên quan AI.
- **Dữ liệu huấn luyện** = hàng nghìn cặp có nhãn "câu sai → câu đúng". Chỉ cần khi
  muốn train. Chưa có, không mua/tải được.

→ **Vẫn bật ghi log feedback đúng/sai từ GĐ2** dù chưa định train. Gần như không
tốn công, nhưng giữ cửa mở. Không bật thì sau này muốn làm phải chờ lại vài tháng.

### Nếu sau này muốn thêm model mà VẪN giữ 0đ

| Cách | Nội dung | Chi phí | Đánh giá |
|---|---|---|---|
| Model nhỏ chuyên việc (PhoBERT/ViT5, ~100–300M params) | Phân loại loại VB, trích họ tên/ngày sinh/CCCD từ đơn, phát hiện ranh giới tách hồ sơ, hậu xử lý OCR (sửa dấu thanh), phát hiện từ khóa nhạy cảm | Chạy trên CPU. Train vài giờ trên GPU thuê, vài trăm nghìn/lượt | **Rất nên làm — GĐ 3** |
| Fine-tune model mở 7–9B bằng LoRA | Dạy văn phong hành chính + cách nhận xét lỗi, thay phần gọi API ở Nhóm B | Cần GPU ≥16GB VRAM (RTX 4060 Ti 16GB hoặc 3090 cũ, ~15–25tr một lần) | Làm được, nhưng sau — GĐ 4+ |
| Train from scratch | Xây model mới hoàn toàn | Hàng nghìn tỷ token + cụm GPU, triệu đô | **Không đặt ra** |

### So sánh các phương án

| Phương án | Đầu tư đầu | Hằng tháng | Phạm vi đạt được |
|---|---|---|---|
| **Không dùng LLM — CHỌN** | 0đ | **0đ** | Trọn A, C, D, E, F + chính tả của B. ~85–90% góp ý |
| Thêm model nhỏ on-prem (GĐ3) | 0đ | 0đ | Thêm: hậu xử lý OCR, trích xuất trường, tách hồ sơ tốt hơn |
| Thêm model mở lớn on-prem | 15–25tr (GPU 16GB) | ≈300–500k điện | Có nhận xét hành văn, chất lượng thấp hơn API. Tùy chọn về sau |
| Gọi API trả phí | 0đ | ≈2,57tr (30 VB/ngày) | Đầy đủ nhất. **Không chọn** |

### Vẫn giữ interface để mở cửa

Mọi lời gọi model đi qua **một interface duy nhất**, 3 implementation:

1. **Tắt hẳn — MẶC ĐỊNH**, chỉ chạy kiểm tra tất định
2. Model mở chạy on-prem (Ollama / vLLM)
3. API ngoài

Prompt + bộ quy tắc lưu ở config. Làm ngay từ đầu gần như 0 công; bỏ qua thì sau
này muốn thêm phải sửa khắp nơi.

### Khuyến nghị

- **Xây toàn bộ không dùng LLM trả phí.** Dồn công sức vào 5 bộ dữ liệu tham chiếu.
- **Vẫn làm interface + ghi log feedback ở GĐ2** dù chưa dùng đến.
- **GĐ3: train model nhỏ on-prem** cho việc hẹp (hậu xử lý OCR, trích xuất trường,
  hỗ trợ tách hồ sơ). Vẫn 0đ vì chạy trên máy sẵn có.
- **Đánh giá lại sau 3 tháng vận hành thật.** Nếu công chức không thấy thiếu phần
  nhận xét hành văn → dừng ở đây. Nếu thấy thiếu → lúc đó đã có dữ liệu để quyết
  định mua GPU hay không.
- **Xuyên suốt: không model nào được tự phán về hiệu lực pháp lý.**

## 6. Nguồn dữ liệu pháp luật

- CSDL quốc gia về văn bản pháp luật (Bộ Tư pháp) — nguồn chính về hiệu lực,
  có phân hệ Quảng Ninh. Không có API công khai → crawler theo lịch + cache cục bộ.
- Công báo Chính phủ — đối chiếu ngày ban hành / ngày hiệu lực
- Cổng thông tin tỉnh Quảng Ninh, HĐND tỉnh
- **Kho văn bản nội bộ của phường: cần 50–100 văn bản thật**, ưu tiên các văn bản
  từng bị trả về kèm lý do

## 7. Lộ trình

| GĐ | Thời gian | Nội dung |
|---|---|---|
| 1 | Tuần 1 | Thu thập văn bản mẫu, phỏng vấn công chức, chốt danh mục lỗi, dựng khung dự án |
| 2 | Tuần 2–4 | MVP: nhận .docx/.doc/.xlsx/PDF text; Nhóm A + B + E; báo cáo lỗi có vị trí; xuất .docx đã sửa; **interface model thay thế được + ghi log phản hồi đúng/sai** |
| 3 | Tuần 5–8 | Kho CSDL pháp luật + crawler, Nhóm C, danh mục cơ quan đã giải thể, **OCR + tách hồ sơ gộp**, **train model nhỏ on-prem**, chat hỏi đáp |
| 4 | Tuần 9–12 | Nhóm D, kiểm tra số liệu/Excel, Nhóm F, wizard tạo văn bản, trích xuất đơn ra Excel, tập huấn |

## 8. Chi phí vận hành

| Khoản | Chi phí |
|---|---|
| Máy chủ | 0đ — dùng máy sẵn có, PostgreSQL 16 + Docker đã chạy |
| Phần mềm | 0đ — toàn bộ mã nguồn mở |
| Dịch vụ AI ngoài | 0đ — **không sử dụng** |
| Crawl CSDL pháp luật | 0đ — dữ liệu công khai, chạy đêm theo lịch |
| **Cộng hằng tháng** | **0đ**, không phụ thuộc số lượng VB kiểm tra |

Khoản đầu tư **tùy chọn** duy nhất: máy có GPU 16GB (~15–25tr) nếu sau này muốn
bổ sung phần nhận xét hành văn mà vẫn không gửi dữ liệu ra ngoài. Không phải điều
kiện để hệ thống chạy — quyết định sau 3 tháng vận hành thật.

## 9. Nguyên tắc bắt buộc khi lập trình

1. **Không gọi API AI trả phí.** Toàn bộ xử lý on-prem. Vẫn viết interface gọi
   model (3 implementation) nhưng mặc định để ở chế độ tắt.
2. **Không cho model tự phán về hiệu lực văn bản.** Mọi kết luận phải xuất phát từ
   dữ liệu tra cứu được, kèm link nguồn + ngày cập nhật. Không tra được →
   trả lời "chưa xác định, đề nghị kiểm tra thủ công".
3. **Ghi log mọi cảnh báo + feedback đúng/sai của user từ GĐ2**, dù chưa định train.
4. **Quy tắc thể thức lưu dưới dạng config**, không hardcode — để cập nhật được
   khi có nghị định mới thay thế NĐ 30/2020.
5. **Thay classifier bằng dropdown ở đâu có thể.** Loại việc, loại văn bản —
   cho user chọn 2 giây, đúng tuyệt đối, 0đ.
6. Kiểm tra nào không chắc chắn tuyệt đối thì đánh dấu "cần người xác nhận".

## 10. Cần chốt trước khi code

| Nội dung | Khuyến nghị |
|---|---|
| Phạm vi GĐ đầu | Nhóm A + B + E + xuất file đã sửa |
| Nơi triển khai | Webapp trong LAN phường (PostgreSQL + Docker sẵn có). User không cài gì |
| **Máy làm server** | Cần 1 máy **bật liên tục giờ làm việc + có backup**. Không cần mua mới. **Máy nào đảm nhận?** |
| Mô hình LLM | **Không dùng API trả phí.** 0đ/tháng, đổi lại mất ~10–15% góp ý (phần nhận xét hành văn) |
| Interface + log | Vẫn làm ở GĐ2 dù chưa dùng — gần như 0 công, giữ cửa mở |
| Dữ liệu đầu vào | Cần 50–100 văn bản thật của phường |
| **Người lập bảng căn cứ theo loại việc** | Bộ dữ liệu duy nhất không tự động hóa được. **Cần công chức văn thư có kinh nghiệm, 2–3 buổi. Ai đảm nhận?** |
