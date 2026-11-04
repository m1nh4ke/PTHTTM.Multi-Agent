# Backend của Gluco

Cài đặt và chạy từ repository đầy đủ theo `../README.md`. Package này chứa FastAPI, CLI ingestion, adapter retrieval/provider và LangGraph. Streamlit ở `../frontend`, danh sách nguồn ở `../knowledge`, bộ đánh giá ở `../evaluation`.

Chạy tại thư mục gốc: `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`, sau khi cài editable bằng `pip install -c backend/constraints.lock -e './backend[dev]'`.

`constraints.lock` khóa phiên bản đã kiểm tra trên Windows x64 / Python 3.14.3. Semantic retrieval cần extra `semantic`. Không đóng gói `.env`, database, cache model hoặc API key. Wheel là artifact backend; để chạy toàn bộ demo cần repository và cấu hình trong README gốc.
