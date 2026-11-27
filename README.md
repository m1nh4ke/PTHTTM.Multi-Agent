# Gluco · Trợ lý kiến thức tiểu đường

Ứng dụng bằng **Streamlit + FastAPI + LangGraph**, dùng knowledge base CDC/NIDDK và Gemini để trả lời bằng tiếng Việt có nguồn. **Rule-based agent** xử lý 10 câu hỏi–trả lời có sẵn trước khi cần gọi Gemini. Neo4j lưu knowledge graph, metadata, đoạn văn và embedding CPU; SQLite lưu hội thoại và snapshot trích dẫn. Hướng dẫn tạo knowledge từ TXT/MD/PDF/DOCX: [NEO4J_KB.md](NEO4J_KB.md).

Giao diện có Hỏi đáp, Đánh giá nguy cơ, Câu hỏi thường gặp, Tra cứu và Tài liệu. Các nhãn thử nghiệm, bộ chọn pipeline, token và trace không xuất hiện trong luồng người dùng. Thông tin hỗ trợ tìm hiểu kiến thức, không thay thế đánh giá của bác sĩ; kiểm chứng bằng LLM vẫn có thể sai.

Giao diện mặc định **tối**. Nút **☀️ Chế độ sáng / 🌙 Chế độ tối** ở thanh bên chuyển bảng màu cho toàn bộ ứng dụng; lựa chọn được giữ khi chuyển trang, tải lại hoặc mở trích dẫn trong cùng URL/hội thoại.

KB bổ sung ba bản tóm tắt nguồn web **Vinmec** bằng tiếng Việt bên cạnh CDC/NIDDK. Snapshot graph nằm ở **`KB_GRAPH.json`**. Xuất lại: `.\.venv\Scripts\python.exe -m app.cli export-graph --output KB_GRAPH.json`.

## Cài và chạy trên Windows PowerShell

Các lệnh dưới đây chạy tại thư mục gốc. Đã kiểm tra trên Python 3.14.3, Windows x64. Dependency được khóa trong `backend/constraints.lock`. Các nền tảng khác cần resolve lock riêng nếu không có wheel tương ứng.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c backend/constraints.lock -e './backend[semantic,prediction,dev]'
```

Nếu chưa có `.env`, sao chép `.env.example` thành `.env` và điền API key. Cấu hình hiện tại dùng `APP_MODE=live`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `EMBEDDING_BACKEND=semantic` và embedding revision cố định. Biến `GOOGLE_GEMINI_API_KEY` được hỗ trợ như alias của `GEMINI_API_KEY`. Lần cập nhật này chỉ sửa các trường cấu hình cần thiết, giữ nguyên API key và thiết lập không liên quan.

Điền `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` trong `.env`. Kiểm tra Neo4j rồi nhập tám nguồn chính thống; cần mạng, chạy lại không nhân bản. Với dữ liệu SQLite đã có, dùng `app.cli migrate-knowledge` thay cho tải lại:

```powershell
.\.venv\Scripts\python.exe -m app.cli neo4j-check
.\.venv\Scripts\python.exe -m app.cli fetch
.\.venv\Scripts\python.exe -m app.cli info
```

Mở hai terminal tại thư mục gốc:

```powershell
# Terminal 1 — backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 2 — frontend
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

Mở **http://127.0.0.1:8501**. API docs: **http://127.0.0.1:8000/docs**. Các endpoint ghi chỉ dành cho máy local; không mở lên mạng khi chưa bổ sung xác thực.

## Đánh giá nguy cơ bằng CNN

Chọn **Đánh giá nguy cơ** ở thanh bên, nhập tuổi, số lần mang thai, glucose sau 2h OGTT và BMI; bốn chỉ số còn lại có thể để trống, có cảnh báo điền trung vị. Model có phạm vi nữ từ 21 tuổi theo dataset được duyệt. Kết quả là ước lượng `P(Outcome=1)` đã hiệu chỉnh, không phải chẩn đoán hoặc dự báo 5/10 năm. Không lưu thông số vào hội thoại, không gửi tới Gemini. Nút hỏi đáp chuyển câu hỏi giải thích chung sang RAG mà không kèm thông số.

Đã đóng gói model thực tại `ml/artifacts/`, dùng Basic CNN 22.849 tham số chuyển kiến trúc notebook sang PyTorch CPU. Không cần train lại để sử dụng. Test 154 mẫu: ROC-AUC 0,7963; accuracy 71,43%; độ nhạy tại ngưỡng 0,5 là 50%, độ đặc hiệu 83%. Chưa thẩm định lâm sàng; kết quả thấp không loại trừ bệnh.

Chi tiết dataset, split độc lập train/validation/calibration/test, huấn luyện lại, metrics và API xem [ml/README.md](ml/README.md). Có thể cấu hình `PREDICTION_MODEL_DIR`, mặc định `ml/artifacts`. Thiếu/hỏng model trả lỗi dịch vụ, không tạo kết quả thay thế. Prediction không gọi Gemini và chạy được trong backend kiểm thử không có API key; phần giải thích live vẫn cần cấu hình Gemini.

Nếu đã di chuyển thư mục project, chạy lại lệnh `pip install ... -e './backend[semantic,prediction,dev]'` để sửa đường dẫn editable trong môi trường cũ.

## Thư viện hỏi đáp và rule-based agent

`knowledge/faqs.json` chứa 10 câu hỏi–trả lời tiếng Việt, các cách hỏi tương đương và nguồn cho từng ý. `GET /api/faqs` trả danh sách cùng khả năng sử dụng nguồn. Chọn câu hỏi hoặc nhập đúng câu/cách hỏi tương đương sẽ đi qua rule-based agent: không gọi Gemini, lưu câu trả lời và snapshot nguồn vào hội thoại.

Quy tắc chỉ khớp toàn bộ câu sau chuẩn hóa dấu/chữ hoa/dấu câu, không khớp mơ hồ theo từ khóa để tránh trả sai cho câu hỏi cá nhân. Mỗi nguồn được gắn content hash của phiên bản đã đối chiếu; nguồn inactive, chưa index, đổi model hoặc thay nội dung khiến mục hỏi đáp chờ cập nhật. `backend/scripts/build_faq_catalog.py` dùng để đóng gói lại sau khi đã đọc và kiểm tra nội dung nguồn mới; không chạy tự động khi nguồn thay đổi.

Câu hỏi khác đi qua graph điều phối → tra cứu → hỏi đáp → kiểm chứng. Không có fallback giấu lỗi Gemini thành câu trả lời cố định. Dữ liệu từ test provider vẫn tách riêng trong backend và bị loại khỏi lịch sử/tài liệu của giao diện bằng `production_only=true`; không đổi nhãn để trình bày như câu trả lời thật.

## Semantic search

Đã kiểm tra ngày **2026-11-04** với model [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), Apache-2.0, revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, **384 chiều**, cửa sổ **128 token**. Trọng số float32 khoảng 470,615,040 byte (~449 MiB); cần thêm RAM cho PyTorch và tokenizer, nên dành khoảng 2 GB RAM trống (ước lượng, chưa đo peak RAM). Không cần GPU/API key cho embedding.

```powershell
.\.venv\Scripts\python.exe -m pip install -c backend/constraints.lock -e './backend[semantic,dev]'
$env:EMBEDDING_BACKEND = 'semantic'
$env:EMBEDDING_MODEL = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
$env:EMBEDDING_REVISION = 'e8f8c211226b894fcb81acc59f3b34ba3efd5f42'
.\.venv\Scripts\python.exe -m app.cli reindex-all
```

Chạy backend trong terminal có cùng biến môi trường, hoặc thêm các biến này vào `.env`. Đổi embedding/revision cần reindex; tài liệu thuộc fingerprint khác bị loại khỏi retrieval. Neo4j lọc tài liệu ready, phiên bản hiện tại, topic và fingerprint trước khi xếp hạng cosine; hiện quét chính xác trên KB nhỏ, chưa dùng ANN vector index. `EMBEDDING_CACHE_DIR` cho phép tái sử dụng cache có sẵn; `EMBEDDING_LOCAL_FILES_ONLY=true` dùng model đã tải mà không truy cập Hugging Face lúc khởi động. Trên máy triển khai hiện tại đã chuyển 8 nguồn, 128 chunk sang Neo4j.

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
- **Neo4j trả 503:** kiểm tra `.env`, database, quyền tạo constraint và kết nối bằng `app.cli neo4j-check`; ứng dụng không tự chuyển sang kho khác.
- **KB trống:** chạy `app.cli fetch` hoặc tạo knowledge từ TXT/MD/PDF/DOCX cùng metadata từ trang Tài liệu. Khi chuyển từ bản cũ, dùng `app.cli migrate-knowledge`. Report tải lỗi ở `data/ingestion_report.json`.
- **Đổi model nhưng không ra kết quả:** reindex bằng đúng embedding model/revision mà backend đang dùng.
- **429:** hết quota/rate limit. Đợi hạn mức, kiểm tra tài khoản; không có fallback sang dịch vụ trả phí.
- **401/403:** kiểm tra key/quyền model; không retry vô hạn. Không đưa key vào frontend hoặc ảnh chụp.
- **Hugging Face bị chặn:** tải model khi có mạng, hoặc đặt cache có sẵn và `EMBEDDING_LOCAL_FILES_ONLY=true`. Warning symlink trên Windows không ngăn chạy và không đòi quyền admin.
- **Model nhỏ trả đoạn chưa sát:** xem excerpt và kiểm chứng; không diễn giải score thành xác suất đúng. Chưa hiệu chỉnh ngưỡng hoặc có đánh giá lâm sàng.

Tiến độ, lệnh thực chạy và giới hạn còn lại: `IMPLEMENTATION_STATUS.md`. Kịch bản trình bày: `DEMO_SCRIPT.md`.
