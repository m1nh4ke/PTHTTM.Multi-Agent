# Gluco · Trợ lý kiến thức tiểu đường

Ứng dụng bằng **Streamlit + FastAPI + LangGraph**, dùng knowledge base CDC/NIDDK và Gemini để trả lời bằng tiếng Việt có nguồn. **Rule-based agent** xử lý 10 câu hỏi–trả lời có sẵn trước khi cần gọi Gemini. SQLite lưu hội thoại và snapshot nguồn; Chroma + embedding CPU phục vụ tra cứu.

Giao diện có Hỏi đáp, Câu hỏi thường gặp, Tra cứu và Tài liệu. Các nhãn thử nghiệm, bộ chọn pipeline, token và trace không xuất hiện trong luồng người dùng. Thông tin hỗ trợ tìm hiểu kiến thức, không thay thế đánh giá của bác sĩ; kiểm chứng bằng LLM vẫn có thể sai.

Giao diện mặc định **tối**. Nút **☀️ Chế độ sáng / 🌙 Chế độ tối** ở thanh bên chuyển bảng màu cho toàn bộ ứng dụng; lựa chọn được giữ khi chuyển trang, tải lại hoặc mở trích dẫn trong cùng URL/hội thoại.

## Cài và chạy trên Windows PowerShell

Các lệnh dưới đây chạy tại thư mục gốc. Đã kiểm tra trên Python 3.14.3, Windows x64. Dependency được khóa trong `backend/constraints.lock`. Các nền tảng khác cần resolve lock riêng nếu không có wheel tương ứng.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c backend/constraints.lock -e './backend[semantic,dev]'
```

Nếu chưa có `.env`, sao chép `.env.example` thành `.env` và điền API key. Cấu hình hiện tại dùng `APP_MODE=live`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `EMBEDDING_BACKEND=semantic` và embedding revision cố định. Biến `GOOGLE_GEMINI_API_KEY` được hỗ trợ như alias của `GEMINI_API_KEY`. Lần cập nhật này chỉ sửa các trường cấu hình cần thiết, giữ nguyên API key và thiết lập không liên quan.

Nhập tám nguồn chính thống vào SQLite; cần mạng, chạy lại không nhân bản:

```powershell
.\.venv\Scripts\python.exe -m app.cli fetch
.\.venv\Scripts\python.exe -m app.cli info
```

Mở hai terminal tại thư mục gốc:

```powershell
# Terminal 1 — backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 2 — frontend
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

Mở **http://127.0.0.1:8501**. API docs: **http://127.0.0.1:8000/docs**. Các endpoint ghi chỉ dành cho máy local; không mở lên mạng khi chưa bổ sung xác thực.

## Thư viện hỏi đáp và rule-based agent

`knowledge/faqs.json` chứa 10 câu hỏi–trả lời tiếng Việt, các cách hỏi tương đương và nguồn cho từng ý. `GET /api/faqs` trả danh sách cùng khả năng sử dụng nguồn. Chọn câu hỏi hoặc nhập đúng câu/cách hỏi tương đương sẽ đi qua rule-based agent: không gọi Gemini, lưu câu trả lời và snapshot nguồn vào hội thoại.

Quy tắc chỉ khớp toàn bộ câu sau chuẩn hóa dấu/chữ hoa/dấu câu, không khớp mơ hồ theo từ khóa để tránh trả sai cho câu hỏi cá nhân. Mỗi nguồn được gắn content hash của phiên bản đã đối chiếu; nguồn inactive, chưa index, đổi model hoặc thay nội dung khiến mục hỏi đáp chờ cập nhật. `backend/scripts/build_faq_catalog.py` dùng để đóng gói lại sau khi đã đọc và kiểm tra nội dung nguồn mới; không chạy tự động khi nguồn thay đổi.

Câu hỏi khác đi qua graph điều phối → tra cứu → hỏi đáp → kiểm chứng. Không có fallback giấu lỗi Gemini thành câu trả lời cố định. Dữ liệu từ test provider vẫn tách riêng trong backend và bị loại khỏi lịch sử/tài liệu của giao diện bằng `production_only=true`; không đổi nhãn để trình bày như câu trả lời thật.

## Semantic search

Đã kiểm tra ngày **2026-11-04** với model [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), Apache-2.0, revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, **384 chiều**, cửa sổ **128 token**. Trọng số float32 khoảng 470,615,040 byte (~449 MiB); cần thêm RAM cho PyTorch, tokenizer và Chroma, nên dành khoảng 2 GB RAM trống (ước lượng, chưa đo peak RAM). Không cần GPU/API key cho embedding.

```powershell
.\.venv\Scripts\python.exe -m pip install -c backend/constraints.lock -e './backend[semantic,dev]'
$env:EMBEDDING_BACKEND = 'semantic'
$env:EMBEDDING_MODEL = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
$env:EMBEDDING_REVISION = 'e8f8c211226b894fcb81acc59f3b34ba3efd5f42'
.\.venv\Scripts\python.exe -m app.cli reindex-all
```

Chạy backend trong terminal có cùng biến môi trường, hoặc thêm các biến này vào `.env`. Đổi embedding/revision cần reindex; tài liệu thuộc fingerprint khác bị loại khỏi retrieval. Chroma lọc ID của tài liệu ready/phiên bản hiện tại trước khi xếp hạng. `EMBEDDING_CACHE_DIR` cho phép tái sử dụng cache có sẵn; `EMBEDDING_LOCAL_FILES_ONLY=true` dùng model đã tải mà không truy cập Hugging Face lúc khởi động. Trên máy triển khai hiện tại đã tái sử dụng cache và reindex 8 nguồn thành 128 chunk.

Chunking bám heading và giới hạn tokenizer thực tế, overlap 12 từ; dùng chunk nhỏ hơn mục tiêu 300–600 token ban đầu vì model có cửa sổ 128 token. Không âm thầm truncate chunk hoặc dùng vector ngẫu nhiên. Chất lượng retrieval mới được smoke test trên một số câu Việt/Anh; chưa có recall@k đã gán nhãn đầy đủ.

## Gemini thật

SDK chính thức [Google GenAI](https://ai.google.dev/gemini-api/docs/structured-output) dùng Pydantic với `response_json_schema`. Ngày 2026-11-04 đã kiểm tra [Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) và thực chạy thành công câu hỏi ngoài thư viện về yếu tố ảnh hưởng HbA1c: HTTP 200, 4 lần gọi API, 2 trích dẫn, verifier pass. Báo cáo `data/live_chat_smoke.json`. Đây là smoke test, không phải đánh giá toàn bộ độ đúng y khoa. Model có free tier theo [pricing](https://ai.google.dev/gemini-api/docs/pricing), nhưng quota/billing cụ thể của tài khoản chưa được kiểm toán. Không bật billing hoặc tự đổi dịch vụ. Xem thêm [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) và [điều khoản dữ liệu](https://ai.google.dev/gemini-api/terms).

```dotenv
APP_MODE=live
GEMINI_API_KEY=<key của bạn; không commit>
GEMINI_MODEL=gemini-3.5-flash-lite
EMBEDDING_BACKEND=semantic
EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
EMBEDDING_REVISION=e8f8c211226b894fcb81acc59f3b34ba3efd5f42
```

Khởi động lại backend và kiểm tra `/api/health/ready`. “HbA1c là gì?” đi qua rule-based agent; “Những yếu tố nào có thể làm kết quả HbA1c không đáng tin cậy?” đi qua Gemini + KB. API giữ `answer_origin`, trace, usage và verification cho quản trị/kiểm tra; giao diện chỉ hiển thị câu trả lời và nguồn. Rule-based/baseline không gắn `verification=pass` như đã qua LLM verifier. Live thiếu key/model/semantic revision báo lỗi cấu hình, không tự dùng test provider.

Budget chung: tối đa 10 attempt, tối đa 2 vòng sửa/tìm thêm, chỉ viết lại truy vấn một lần, timeout provider 30 giây và toàn lượt 120 giây. Retry tối đa một lần gồm cả sửa JSON; tôn trọng Retry-After và budget. Lỗi auth không retry. Không trả bản nháp chưa đạt khi lỗi/hết thời gian. Token không có dữ liệu usage được ghi `null`/unknown, không ước lượng.

## Kiểm tra và đánh giá

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe -m mypy --config-file backend/pyproject.toml backend/app frontend
.\.venv\Scripts\python.exe -m compileall -q backend/app frontend evaluation backend/scripts
.\.venv\Scripts\python.exe -m pip check
```

Streamlit dùng Python, không có TypeScript/Node build. Typecheck Python và compileall là các bước tương ứng; không tuyên bố đã chạy production build React. Kiểm tra trình duyệt dùng **Microsoft Edge đã cài**, với hai server đang chạy:

```powershell
.\.venv\Scripts\python.exe backend/scripts/browser_smoke.py
```

Script kiểm tra nội dung giao diện, tra cứu → chat, rule-based answer, citation, danh sách FAQ, FAQ → hội thoại, reload và danh sách nguồn; kiểm tra nhãn thử nghiệm và fixture không xuất hiện. Ảnh và báo cáo nằm ở `data/qa/`. `backend/scripts/live_chat_smoke.py` thực hiện một lượt hỏi đáp Gemini qua API local và tiêu thụ quota. Test provider chỉ phục vụ kiểm thử tự động; giao diện không hiển thị câu trả lời từ test provider.

Bộ câu hỏi có 15 development và 35 held-out, xem `evaluation/rubric.md`:

```powershell
.\.venv\Scripts\python.exe evaluation/run.py --split development
# Chỉ chạy held-out sau khi đã chốt prompt/config; không dùng kết quả để tinh chỉnh.
.\.venv\Scripts\python.exe evaluation/run.py --split held_out
```

Runner gọi API đang chạy và sẽ tiêu thụ quota Gemini. `use_rules=false` tắt thư viện câu trả lời cho cả hai pipeline khi so sánh baseline/multi-agent. Kết quả lưu riêng theo mode/split trong `evaluation/results`, với KB snapshot, latency median/p95, attempt, usage, quota error và CSV chờ chấm thủ công. Token unknown/điểm chưa chấm/recall chưa gán nhãn để null. Chưa chạy đánh giá live đầy đủ hoặc kết luận multi-agent tốt hơn. Các kết quả và hội thoại được gitignore.

## Lỗi thường gặp

- **Không kết nối backend:** khởi động FastAPI trước; kiểm tra cổng 8000. Nếu đổi cổng, đặt `API_BASE_URL` ở môi trường của Streamlit.
- **KB trống:** chạy `app.cli fetch` hoặc nhập `.md/.txt` UTF-8 cùng metadata từ trang Tài liệu. Report tải lỗi ở `data/ingestion_report.json`; không lấy fixture thay nguồn thật.
- **Đổi model nhưng không ra kết quả:** reindex bằng đúng embedding model/revision mà backend đang dùng.
- **429:** hết quota/rate limit. Đợi hạn mức, kiểm tra tài khoản; không có fallback sang dịch vụ trả phí.
- **401/403:** kiểm tra key/quyền model; không retry vô hạn. Không đưa key vào frontend hoặc ảnh chụp.
- **Hugging Face bị chặn:** tải model khi có mạng, hoặc đặt cache có sẵn và `EMBEDDING_LOCAL_FILES_ONLY=true`. Warning symlink trên Windows không ngăn chạy và không đòi quyền admin.
- **Model nhỏ trả đoạn chưa sát:** xem excerpt và kiểm chứng; không diễn giải score thành xác suất đúng. Chưa hiệu chỉnh ngưỡng hoặc có đánh giá lâm sàng.

Tiến độ, lệnh thực chạy và giới hạn còn lại: `IMPLEMENTATION_STATUS.md`. Kịch bản trình bày: `DEMO_SCRIPT.md`.
