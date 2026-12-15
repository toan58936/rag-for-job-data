# Job Advisory RAG Chatbot: Tài liệu kỹ thuật

**Dự án:** Trợ lý tìm hiểu thị trường, định hướng kỹ năng & tư vấn nghề nghiệp chuyên ngành Data / AI / BA tại Việt Nam  
**Tính chất:** Dự án kỹ thuật để học và thực hành RAG, không phải sản phẩm production  
**Dữ liệu:** Tin tuyển dụng ITviec và TopCV, batch ngày 2026-08-23 (crawl 2026-09-03)  
**Phiên bản:** 0.2 (đã cập nhật định hướng phát triển kỹ năng, lộ trình mở rộng HR và khai thác kỹ năng 2 lớp)

---

## 1. Tổng quan và định vị

**Mục tiêu cốt lõi.** Xây dựng hệ thống hội thoại kết hợp *truy xuất ngữ nghĩa* (RAG) và *truy vấn dữ liệu có cấu trúc* (Hybrid / Agentic RAG) trên tập tin tuyển dụng thực tế từ ITviec và TopCV.

**Định vị theo 2 giai đoạn trên cùng một lõi kỹ thuật:**

* **Giai đoạn 1 (Hiện tại — Ứng viên, tìm hiểu thị trường & phát triển bản thân):** Tập trung hỗ trợ ứng viên khám phá yêu cầu thực tế của thị trường theo từng vai trò/cấp bậc, phát hiện lỗ hổng kỹ năng (cả kỹ năng chuyên môn lẫn kỹ năng mềm) từ CV, từ đó xác định thứ tự ưu tiên học tập và rèn luyện bản thân.
* **Giai đoạn 2 (Tương lai — Nghiệp vụ HR: Tuyển dụng, C&B & L&D):** Tái sử dụng nguyên lõi dữ liệu, bộ truy xuất và bảng thống kê để mở rộng sang các nghiệp vụ HR như chuẩn hóa JD (JD Benchmarking), sàng lọc CV, tham chiếu mặt bằng lương và xây dựng khung năng lực/nhu cầu đào tạo nội bộ.

**Mục tiêu học tập (song song với mục tiêu sản phẩm).** Mỗi bước xây dựng gắn với một khối kiến thức RAG: chuẩn bị dữ liệu, chunking, embedding, hybrid retrieval, routing/tool-calling, trích xuất có cấu trúc và đánh giá (xem mục 9 và 10).

---

## 2. Bài toán (Problem Statement)

Người tìm việc và người tự học trong nhóm ngành Data/AI/BA gặp ba rào cản lớn khi dùng các cổng tuyển dụng truyền thống:

| # | Rào cản | Ví dụ | Hướng giải quyết |
|---|---|---|---|
| 1 | Tìm kiếm từ khóa cứng dễ bỏ sót hoặc nhiễu | "Data Engineer dùng Spark, hybrid tại TP.HCM, phù hợp 2 năm kinh nghiệm" | Chuyển câu hỏi thành bộ lọc metadata kết hợp tìm kiếm ngữ nghĩa (có cơ chế nới lỏng bộ lọc khi thiếu kết quả) |
| 2 | Khó đánh giá mức độ phù hợp, kỹ năng mềm và định hướng học tập | Phải tự đọc hàng chục JD để so với CV; các tag kỹ năng có sẵn chỉ liệt kê công cụ cứng mà bỏ sót kỹ năng mềm (giao tiếp, làm việc nhóm, tư duy nghiệp vụ) | Dùng RAG đọc trực tiếp toàn văn nhóm JD mục tiêu để tổng hợp cả kỹ năng cứng lẫn kỹ năng mềm cần ưu tiên rèn luyện |
| 3 | Dữ liệu phân mảnh giữa hai nền tảng | Lương ITviec phần lớn ghi USD, TopCV phần lớn ghi VND | Dữ liệu đã quy đổi về triệu VND, hợp nhất trong một kho truy vấn thống nhất |

**Hướng tổng thể.** Khai thác cấu trúc dữ liệu lai (21 trường chuẩn hóa + văn bản mô tả chi tiết). Hệ thống phân tích ý định người dùng để gọi đúng công cụ: lọc metadata + tìm ngữ nghĩa (RAG), đối chiếu CV & Skill Gap, hoặc truy vấn thống kê trực tiếp trên bảng.

**Kiểm chứng giả định bằng dữ liệu thật:**

| Giả định trong mô tả | Kết quả kiểm tra |
|---|---|
| ITviec trả USD, TopCV trả VND | **Đúng phần lớn.** Trong tin có lương, ITviec có 40 tin ghi USD và 3 tin ghi VND. TopCV chủ yếu ghi VND (4 tin ghi USD). `salary_min/max` đã quy đổi về triệu VND. |
| ITviec là công ty product/nước ngoài, TopCV là nội địa/ngân hàng/tập đoàn | **Chưa kiểm chứng.** Dữ liệu không có cột loại hình doanh nghiệp. Coi là giả thuyết nền, không dùng làm điều kiện lọc. |
| Lương dùng để so sánh được | **Hạn chế.** Phần lớn tin không công khai lương (xem mục 4.3), mọi thống kê lương bắt buộc kèm cỡ mẫu `n`. |

---

## 3. Phạm vi dự án

| Hạng mục | Trong phạm vi (Giai đoạn 1) | Ngoài phạm vi (Giai đoạn 1) |
|---|---|---|
| Ngành nghề | Data, AI/ML, Business Analyst (`data_analyst`, `data_engineer`, `ai_engineer`, `ml_engineer`, `data_scientist`, `business_analyst`, ...) | IT ngoài nhóm dữ liệu (Web/Mobile thuần, DevOps, QA/Tester, Embedded, ERP thuần...), ngành phi công nghệ |
| Dữ liệu | Tĩnh, Apache Parquet từ ITviec + TopCV, cuối tháng 8 đến đầu tháng 9/2026 | Crawl thời gian thực, phân tích xu hướng biến động nhiều năm |
| Tính năng | 3 use case lõi (mục 6) phục vụ tìm hiểu thị trường, tra cứu việc làm và định hướng phát triển kỹ năng | Auto-apply, gửi email cho nhà tuyển dụng, chấm điểm/tạo file CV hoàn chỉnh, hệ thống ATS vận hành HR nội bộ |
| Độ minh bạch | Mọi câu trả lời kèm trích dẫn tin gốc, đoạn bằng chứng/lý do phù hợp, mốc ngày thu thập/đăng | Cam kết trạng thái "đang mở tuyển" ở thời điểm hiện tại |

**Các điểm cần chốt phạm vi (xem thêm mục 11):**
- Dữ liệu có các vai trò ngoài danh sách chính: `database_administrator` (17 tin ở mỗi nguồn), `data_labeling` (27 tin TopCV), `ai_researcher`, `data_architect`, `analytics_engineer`, `bi_developer`. Cần quyết định giữ hay loại.
- `ml_engineer` chỉ có 2 tin ở ITviec và không có ở TopCV, nên gần như không đủ mẫu để đánh giá riêng.
- "ERP" nằm ngoài phạm vi, nhưng kỹ năng `ERP/CRM` xuất hiện ở 79 tin TopCV (nhiều tin `business_analyst`). Cần quy tắc rõ cho ranh giới BA và ERP.

---

## 4. Dữ liệu

### 4.1 Các file và vai trò

| File | Số dòng (ITviec / TopCV) | Vai trò đề xuất |
|---|---|---|
| `jobs_*_2026-08-23.parquet` | 183 / 360 | **Corpus chính.** Đã lọc, đã bổ sung cột phân loại |
| `*_enriched.jsonl` | 292 / 427 | Kho tham chiếu. Superset của parquet, chưa lọc |
| `*_normalized.jsonl` | 295 / 430 | Bước trung gian. Thiếu cột phân loại. Không cần cho RAG |

Kết quả đối chiếu thực tế:
- `description_raw` **giống hệt từng ký tự** giữa parquet, enriched và normalized. Bước làm sạch không cắt nội dung mô tả.
- Parquet là tập con của enriched: không có `job_id` mới, thiếu 109 tin ITviec và 67 tin TopCV. Các tin bị loại gồm cả tin lạc đề (QA/QC, Software Engineer Manager) và tin đúng ngành (Senior Data Analyst, Lead Data Engineer). Lý do lọc chưa rõ.
- `job_skills` gần như trùng nhau (180/183 và 355/360 dòng giống hệt theo tập hợp). Ở các dòng khác, parquet có nhiều kỹ năng hơn.
- Một số cột đã bị bỏ khi sang parquet: `posted_date_raw`, `search_keyword`. Trong `source_extra` còn có `crawled_keyword`.

### 4.2 Schema 21 trường (parquet)

| Nhóm | Cột | Kiểu | Ghi chú |
|---|---|---|---|
| Định danh | `job_id` | string | ITviec dùng slug, TopCV dùng ID số |
| | `source` | string | `itviec` / `topcv` |
| | `batch_date` | string | `2026-08-23` |
| | `url` | string | Link tin gốc (dùng để trích dẫn) |
| | `crawled_at` | string (ISO) | Thời điểm crawl |
| | `listing_position` | int | Vị trí trong trang kết quả |
| | `data_completeness` | string | Luôn `full` |
| Nội dung | `title` | string | |
| | `company_name` | string | |
| | `locations` | list\<string\> | Có thể nhiều địa điểm |
| | `description_raw` | string | Mô tả gốc, nguyên văn |
| | `job_skills` | list\<string\> | Kỹ năng trích theo rule (thiên về công cụ cứng, có tin rỗng) |
| Phân loại (suy ra) | `work_mode` | string | `onsite` / `hybrid` / `remote` |
| | `seniority_level` | string | `fresher`, `junior`, `middle`, `senior`, `lead`, `manager`, `expert`, `director`, `principal` (ITviec), `staff` (TopCV) |
| | `job_role` | string | 11 giá trị ITviec, 8 giá trị TopCV |
| Lương | `salary_status` | string | `disclosed` / `negotiable` |
| | `salary_min`, `salary_max` | double | Null khi không công khai |
| | `salary_currency` | string | Luôn `VND (Millions)` |
| Ngày | `posted_date` | string | Ngày đăng đã quy đổi |
| Dữ liệu thô gốc | `source_extra` | string (JSON) | Chứa `salary_raw`, `location_raw`, **`requirements_raw`**, **`benefits_raw`**, `deadline_raw`, `experience_raw`, `job_expertise`, `crawled_keyword`, `merged_job_ids`, `merged_sources` |

### 4.3 Thống kê chính

| Chỉ số | ITviec | TopCV |
|---|---|---|
| Số tin | 183 | 360 |
| Công ty khác nhau | 125 | 258 |
| Ngày đăng | 2026-07-06 đến 2026-08-23 | 2026-07-24 đến 2026-08-23 |
| Có lương công khai | 45 (khoảng 25%) | 168 (khoảng 47%) |
| Địa điểm nổi bật | TP.HCM 105, Hà Nội 89 | Hà Nội 282, TP.HCM 69 |
| Cấp bậc phổ biến nhất | `senior` (69) | `middle` (112) |
| Vai trò phổ biến nhất | `ai_engineer` (53) | `business_analyst` (134) |
| Tin tiếng Việt (có dấu) | khoảng 42% | khoảng 83% |
| Tin thiếu `job_skills` | 3 | 9 |
| Độ dài mô tả + yêu cầu + quyền lợi (trung vị) | khoảng 3.200 ký tự | khoảng 2.450 ký tự |

### 4.4 Vấn đề chất lượng dữ liệu đã phát hiện

1. **Lương thưa.** Hơn một nửa tin không có `salary_min/max`. Thống kê lương chỉ chạy trên mẫu nhỏ, cần luôn báo cỡ mẫu `n`.
2. **Lỗi chuẩn hóa lương.** Một số tin TopCV có `salary_raw` dạng "Tới 25 triệu" hoặc "Tới 35 triệu" nhưng bị gắn `negotiable`, nên `salary_min/max` null dù có số. Có thể sửa từ `salary_raw`.
3. **Ô vai trò × cấp bậc thưa.** Chỉ 10/49 ô ở ITviec và 24/46 ô ở TopCV có từ 5 tin trở lên.
4. **Nhãn phân loại có thể sai.** Ví dụ: tin "Kế toán tổng hợp và phân tích dữ liệu" bị gán `data_analyst`; tin có lương 800–2.000 USD và yêu cầu tiếng Nhật N2 bị gán `fresher`. Không nên tin tuyệt đối vào lọc cứng khi chưa có cơ chế fallback.
5. **Giới hạn của `job_skills` trích theo rule.** Cột này chủ yếu bắt được từ khóa công cụ cứng, viết chưa đồng nhất, và **không khai thác được kỹ năng mềm, tư duy nghiệp vụ hay cách phối hợp** (giao tiếp, làm việc nhóm, quản lý stakeholder...) vốn nằm trong văn bản tự nhiên.
6. **Có thể trùng tin giữa hai nguồn** (cùng công ty, cùng vị trí). Cần dedup theo `(title, company_name)` hoặc độ giống nội dung.
7. **Hai ngôn ngữ.** ITviec nhiều mô tả tiếng Anh, TopCV chủ yếu tiếng Việt. Câu hỏi tiếng Việt phải tìm được JD tiếng Anh.
8. **Phần yêu cầu và quyền lợi nằm trong `source_extra`**, không nằm trong `description_raw`. Nếu chỉ nhúng `description_raw` thì sẽ mất phần lớn thông tin về kỹ năng chuyên môn và kỹ năng mềm.

---

## 5. Kiến trúc đề xuất

```
                         ┌──────────────────────────────┐
  Parquet (ITviec+TopCV) │ 0. Làm sạch & chuẩn hóa nhẹ  │ sửa lương "Tới X", alias công cụ cơ bản, dedup
                         └──────────────┬───────────────┘
                                        │
                         ┌──────────────▼───────────────┐
                         │ 1. Dựng corpus               │ 1 document / job: title + công ty + mô tả
                         │    (document + metadata)     │ + yêu cầu + quyền lợi; metadata kèm theo
                         └──────┬───────────────┬───────┘
                                │               │
                  ┌─────────────▼──┐    ┌───────▼──────────────┐
                  │ Vector store + │    │ Bảng có cấu trúc     │
                  │ BM25 (Hybrid)  │    │ (DuckDB / pandas +   │
                  │ + Metadata     │    │ bảng phẳng skill/loc)│
                  └─────────────┬──┘    └───────┬──────────────┘
                                │               │
 Câu hỏi / CV ──► ┌─────────────▼───────────────▼──────────────┐
                  │ 2. Router / Tool Calling (hỗ trợ gọi gộp)  │
                  │  • tìm việc     → filter (có fallback) +   │
                  │                   hybrid search + rerank   │
                  │  • CV & kỹ năng → RAG đọc toàn văn top-k   │
                  │                   JD (kỹ năng cứng + mềm)  │
                  │  • thống kê     → text-to-query trên bảng  │
                  └─────────────────────┬──────────────────────┘
                                        │
                          ┌─────────────▼──────────────┐
                          │ 3. Sinh câu trả lời        │ LLM, grounded vào kết quả truy xuất
                          │    + trích dẫn bằng chứng  │ job_id, url, đoạn trích, batch_date
                          └────────────────────────────┘
```

**Nguyên tắc thiết kế cốt lõi:**

* **Khai thác kỹ năng theo 2 lớp (RAG vs. Structured):**
  * *Lớp 1 — RAG đọc sâu toàn văn JD:* Khi cần tìm hiểu kỹ năng mềm (giao tiếp, làm việc nhóm, thuyết trình, làm việc với stakeholder), tư duy nghiệp vụ hoặc đối chiếu CV để định hướng tự học, hệ thống truy xuất top-$k$ JD đầy đủ (`description_raw` + `requirements_raw`) và để LLM trực tiếp phân tích từ văn bản gốc kèm trích dẫn bằng chứng.
  * *Lớp 2 — Cột `job_skills` có cấu trúc:* Giữ vai trò điểm neo để lọc nhanh và đếm chính xác tần suất công cụ cứng trên toàn bộ 543 tin ở UC3.
* **Hai kho dữ liệu, hỗ trợ gọi công cụ linh hoạt (Tool Calling):** Dùng cơ chế gọi tool để xử lý được cả câu hỏi lai (ví dụ: *"Lương trung bình của Senior Data Engineer là bao nhiêu và gợi ý 3 tin tiêu biểu?"*).
* **Lọc cứng có cơ chế nới lỏng (Soft Fallback):** Vì tập dữ liệu nhỏ (543 tin) và nhãn `job_role` / `seniority_level` có thể nhiễu, nếu lọc cứng trả về quá ít kết quả thì tự động nới lỏng bộ lọc phụ và để Hybrid Search + Reranker xếp hạng.
* **Mọi con số phải có cỡ mẫu** và mọi nhận định về kỹ năng đều phải có trích dẫn nguồn.
* **Mỗi job là một đơn vị truy xuất:** Nếu thử nghiệm cắt theo mục (mô tả / yêu cầu / quyền lợi), áp dụng kỹ thuật **Parent-Document Retrieval** (truy xuất theo đoạn, gom theo `job_id` rồi đưa toàn bộ JD vào bước tổng hợp).

---

## 6. Ba use case lõi

### UC1: Tìm kiếm việc làm và tham khảo yêu cầu thị trường
- **Đầu vào:** Câu hỏi tự nhiên, ví dụ *"Data Engineer dùng Spark, hybrid ở TP.HCM, khoảng 2 năm kinh nghiệm"* hoặc *"Tìm các vị trí Data Analyst chú trọng kỹ năng giao tiếp và trình bày với khách hàng"*.
- **Xử lý:** Trích điều kiện cứng (`job_role`, `seniority_level`, `work_mode`, `locations`, lương) thành bộ lọc metadata (có fallback nếu kết quả rỗng), kết hợp tìm kiếm lai (Vector + BM25 có mở rộng từ khóa song ngữ), sau đó rerank. Với câu hỏi về kỹ năng mềm, ưu tiên tìm kiếm ngữ nghĩa trên toàn văn thay vì lọc theo `job_skills`.
- **Đầu ra:** Danh sách job, lý do phù hợp, link và ngày đăng.
- **Kỹ thuật học được:** query parsing, filtered/hybrid retrieval, bilingual query expansion, rerank.
- **Lưu ý:** "2 năm kinh nghiệm" không có cột số riêng; cần suy từ `seniority_level` hoặc `experience_raw` trong `source_extra`.

### UC2: Đối chiếu CV, phân tích Skill Gap và định hướng phát triển bản thân
- **Đầu vào:** Văn bản CV (kèm vị trí/cấp bậc mục tiêu nếu có).
- **Xử lý:**
  1. Truy xuất nhóm top-$k$ JD sát nhất với hồ sơ hoặc mục tiêu nghề nghiệp của người dùng (lấy đủ toàn văn `description_raw` + `requirements_raw`).
  2. Dùng RAG để LLM đọc trực tiếp CV và toàn văn nhóm JD mục tiêu, tổng hợp khoảng trống kỹ năng theo 2 nhóm: **Kỹ năng chuyên môn/công cụ** (có đối chiếu thêm với `job_skills`) và **Kỹ năng mềm / tư duy nghiệp vụ** (giao tiếp, làm việc nhóm, quản lý dự án, trình bày...).
  3. Xếp hạng mức độ ưu tiên học tập dựa trên tần suất xuất hiện trong nhóm JD mục tiêu.
- **Đầu ra:** Top JD phù hợp, danh sách kỹ năng cần ưu tiên rèn luyện (tách rõ cứng & mềm), trích dẫn đoạn yêu cầu thực tế từ JD làm căn cứ.
- **Kỹ thuật học được:** RAG phân tích ngữ cảnh sâu, structured extraction, tổng hợp đa tài liệu (multi-document synthesis), chống bịa kỹ năng.

### UC3: Hỏi đáp thống kê thị trường
- **Đầu vào:** Ví dụ *"Có bao nhiêu tin `data_engineer` cấp `senior` ở Hà Nội?"*, *"Công cụ nào phổ biến nhất ở `ai_engineer`?"*, *"Lương trung bình của `data_analyst`?"*.
- **Xử lý:** Text-to-SQL/Pandas chạy trên bảng đã chuẩn hóa (tách sẵn bảng phẳng `job_id - skill` và `job_id - location` trong DuckDB để tránh lỗi cú pháp `UNNEST`/`explode`), thực thi thật và trả số liệu kèm cỡ mẫu.
- **Đầu ra:** Con số, điều kiện lọc đã dùng, cảnh báo khi `n` nhỏ hoặc lương thiếu nhiều.
- **Kỹ thuật học được:** tool calling, text-to-query an toàn (chỉ đọc, whitelist cột), xử lý null.
- **Lưu ý:** Đặt ngưỡng tối thiểu (ví dụ $n \ge 5$) trước khi báo lương trung bình theo nhóm.

---

## 7. Yêu cầu minh bạch đầu ra

Mỗi câu trả lời cần có:
- danh sách nguồn: `job_id`, `title`, `company_name`, `url`,
- **bằng chứng & lý do phù hợp** (khớp điều kiện nào, đoạn yêu cầu kỹ năng cứng/mềm trích từ JD),
- **mốc dữ liệu:** `batch_date` / `crawled_at` / `posted_date`, kèm lời nhắc đây là lát cắt tĩnh,
- với thống kê: điều kiện lọc, cỡ mẫu `n`, số tin thiếu lương,
- khi không đủ căn cứ: nói rõ "không tìm thấy trong dữ liệu" thay vì suy đoán.

---

## 8. Đánh giá

Xây bộ đánh giá nhỏ nhưng làm sớm và chạy lại sau mỗi thay đổi lớn:

| Thành phần | Cách làm | Chỉ số |
|---|---|---|
| Retrieval | 30–50 câu hỏi mẫu (gồm cả câu hỏi công cụ cứng lẫn kỹ năng mềm/song ngữ), tự gắn nhãn vài `job_id` đúng | Recall@k, MRR |
| Lọc metadata | Câu hỏi có điều kiện cứng | Tỷ lệ kết quả vi phạm điều kiện, tỷ lệ kích hoạt fallback hợp lý |
| Thống kê | 15 câu hỏi có đáp án tính tay bằng pandas | Tỷ lệ số liệu khớp 100% |
| Skill Gap & Tư vấn học tập | 3–5 CV giả có sẵn danh sách kỹ năng cứng & mềm bị thiếu | Độ phủ kỹ năng thiếu, tỷ lệ kỹ năng có bằng chứng trích dẫn từ JD |
| Grounding | Kiểm tra từng nhận định có nguồn trong ngữ cảnh | Tỷ lệ câu có trích dẫn đúng, tỷ lệ bịa |

---

## 9. Lộ trình tìm hiểu cơ sở lý thuyết RAG (gắn với dự án)

Mỗi chặng gồm: *học gì*, *vì sao cần cho dự án này*, *thực hành nhỏ* trên chính dữ liệu của dự án.

### Chặng A: Nền tảng RAG
- **Học:** RAG là gì (Lewis et al., 2020), khác gì fine-tuning và long-context; pipeline cơ bản gồm index, retrieve, augment, generate; các kiểu lỗi (không tìm thấy, tìm sai, sinh bịa).
- **Vì sao cần:** Hiểu khi nào dùng RAG (đọc hiểu kỹ năng mềm, tư vấn ngữ cảnh) và khi nào dùng bảng (đếm, tính lương trung bình).
- **Thực hành:** Lấy 20 tin, hỏi LLM trực tiếp khi dán nguyên văn vào prompt, rồi ghi lại điểm hạn chế (độ dài, chi phí, nhầm lẫn).

### Chặng B: Chuẩn bị dữ liệu và chunking
- **Học:** Thiết kế document, chiến lược chunking (cố định, theo cấu trúc, ngữ nghĩa), Parent-Document Retrieval, gắn metadata.
- **Vì sao cần:** `description_raw`, `requirements_raw` và `benefits_raw` nằm ở các trường khác nhau; quyết định ghép hay tách ảnh hưởng trực tiếp tới khả năng tìm kỹ năng mềm và yêu cầu đa tiêu chí.
- **Thực hành:** Dựng corpus theo hai cách (1 chunk/job và 3 chunk/job kèm Parent-Document), so sánh bằng 10 câu hỏi mẫu.

### Chặng C: Embedding và tìm kiếm vector
- **Học:** Embedding, độ đo tương đồng (cosine, dot), ANN và các index (HNSW, IVF), embedding đa ngôn ngữ cho tiếng Việt kèm tiếng Anh.
- **Vì sao cần:** Hai nguồn khác ngôn ngữ; câu hỏi tiếng Việt (đặc biệt về kỹ năng mềm, vai trò) phải tìm được JD tiếng Anh.
- **Thực hành:** Thử 2–3 model embedding (ví dụ `bge-m3`, `gemini-embedding-001` hoặc `text-embedding-3-small`), đo Recall@k trên câu hỏi chéo ngôn ngữ.

### Chặng D: Truy xuất lai (Hybrid retrieval)
- **Học:** Tìm từ khóa (BM25) và tìm vector, Reciprocal Rank Fusion (RRF), metadata filtering (pre-filter, post-filter, fallback), mở rộng từ khóa song ngữ, reranking (cross-encoder).
- **Vì sao cần:** Tên công cụ (`Spark`, `dbt`, `Power BI`) cần khớp chính xác; kỹ năng mềm và ngữ cảnh cần khớp ngữ nghĩa; điều kiện cứng cần lọc linh hoạt.
- **Thực hành:** So sánh chỉ vector, chỉ BM25 và hybrid cho cả câu hỏi chứa tên công cụ lẫn câu hỏi kỹ năng mềm.

### Chặng E: Truy vấn dữ liệu có cấu trúc và Tool Calling
- **Học:** Text-to-SQL/Pandas, schema linking, chuẩn hóa bảng phẳng cho cột list, thực thi an toàn (chỉ đọc, whitelist), tool-calling / agent (ReAct).
- **Vì sao cần:** Câu hỏi thống kê không thể dùng RAG thuần; câu hỏi lai cần gọi đồng thời tool thống kê và tool tìm kiếm.
- **Thực hành:** Viết 15 câu hỏi thống kê + 5 câu hỏi lai, so kết quả chatbot với kết quả pandas tính tay.

### Chặng F: Trích xuất có cấu trúc và phân tích Skill Gap đa tài liệu
- **Học:** Structured output (JSON schema), tổng hợp thông tin từ nhiều tài liệu (multi-document synthesis), trích xuất kỹ năng mềm từ văn bản tự do kèm bằng chứng.
- **Vì sao cần:** CV và yêu cầu kỹ năng mềm trong JD đều là văn bản tự do; cần tổng hợp có hệ thống mà không bịa đặt.
- **Thực hành:** Viết 3 CV giả, chạy RAG phân tích kỹ năng cứng & mềm cần học trên top-5 JD, đối chiếu với đáp án chuẩn tay.

### Chặng G: Sinh câu trả lời có căn cứ (Grounding) và trích dẫn
- **Học:** Prompt cho RAG, ép trích dẫn `job_id` / `url` / đoạn văn gốc, giảm bịa (từ chối khi thiếu căn cứ).
- **Vì sao cần:** Yêu cầu minh bạch ở mục 7.
- **Thực hành:** Kiểm tra từng câu trả lời có trích dẫn khớp hoàn toàn với ngữ cảnh đã truy xuất hay không.

### Chặng H: Đánh giá
- **Học:** Đánh giá retrieval (Recall@k, MRR, nDCG), đánh giá sinh (faithfulness, answer relevance), LLM-as-judge và hạn chế.
- **Vì sao cần:** Đo lường khách quan tác động của từng cải tiến kỹ thuật.
- **Thực hành:** Hoàn thiện bộ đánh giá ở mục 8 và chạy lại sau mỗi thay đổi lớn.

---

## 10. Lộ trình xây dựng

| Bước | Nội dung | Chặng lý thuyết | Sản phẩm đầu ra |
|---|---|---|---|
| 0 | Làm sạch: sửa lương "Tới X", chuẩn hóa nhẹ alias công cụ cứng (không ép làm bảng kỹ năng mềm thủ công), dedup hai nguồn, chốt giữ/loại vai trò, tạo bảng phẳng cho DuckDB | A | Parquet đã làm sạch, file DuckDB, báo cáo thay đổi |
| 1 | Dựng corpus: ghép `description_raw` + `requirements_raw` + `benefits_raw`, gắn metadata | B | `corpus.jsonl` |
| 2 | Embedding đa ngôn ngữ và vector store, truy xuất thuần ngữ nghĩa | C | Index và script truy vấn |
| 3 | Metadata filter (có fallback), hybrid (BM25 + vector) và rerank | D | Retriever hoàn chỉnh cho UC1 |
| 4 | Tool Calling và text-to-query trên bảng | E | UC3 và câu hỏi lai chạy được |
| 5 | RAG đối chiếu CV & tổng hợp Skill Gap (kỹ năng cứng + mềm) | F | UC2 chạy được |
| 6 | Trích dẫn, grounding, bộ đánh giá, tổng kết | G, H | Chatbot hoàn chỉnh + báo cáo đánh giá |

*Hướng mở rộng Giai đoạn 2 (HR & L&D):* Khi cần thống kê toàn cục về kỹ năng mềm/khung năng lực trên toàn bộ 543 tin cho nghiệp vụ HR, bổ sung một bước chạy LLM trích xuất offline để sinh thêm cột `soft_skills` / `competencies` vào bảng dữ liệu.

---

## 11. Rủi ro, giả định và điểm cần chốt

**Rủi ro**
- Dữ liệu nhỏ (543 tin), kết quả thống kê và đánh giá có độ nhiễu cao.
- Nhãn `job_role` và `seniority_level` suy ra tự động có thể sai, dễ làm lọc cứng bỏ sót nếu không có fallback hoặc rà soát lại.
- Lương thiếu nhiều, nên các so sánh lương có thể lệch theo nhóm công khai lương.
- Dữ liệu là lát cắt tĩnh tháng 8/2026, nên câu trả lời chỉ mang tính tham khảo tại thời điểm thu thập.
- Khả năng trùng tin giữa hai nguồn làm lệch thống kê nếu không dedup.

**Điểm cần chốt trước khi xây dựng (kèm gợi ý nhanh)**
1. **Vai trò giữ/loại:** Nên giữ `analytics_engineer`, `bi_developer`, `data_architect`, `ai_researcher`; cân nhắc loại `data_labeling` và `database_administrator` để tránh loãng thống kê.
2. **Ranh giới BA và ERP:** Giữ tin `business_analyst` có kỹ năng `ERP/CRM` nếu mô tả là BA phần mềm/nghiệp vụ; loại tin triển khai ERP thuần.
3. **Parquet hay Enriched:** Rà nhanh tập bị loại (109 tin ITviec + 67 tin TopCV) xem có nên khôi phục các tin đúng ngành bị lọc nhầm hay không.
4. **Tin "Tới X triệu":** Giữ `salary_min = null`, gán `salary_max = X` và gắn trạng thái riêng (`up_to`) thay vì `negotiable`.
5. **Model Embedding & LLM (Bước 2):** Chốt cụ thể trước khi bước sang Chặng C (gợi ý ưu tiên model đa ngôn ngữ như `bge-m3` hoặc API embedding hiện đại).