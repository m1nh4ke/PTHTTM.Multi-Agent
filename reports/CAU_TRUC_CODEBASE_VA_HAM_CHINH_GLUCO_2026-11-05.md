# Gluco – Cấu trúc codebase và các hàm chính

# Chương 1: Tổng quan cấu trúc codebase

## 1.1. Mục đích và phạm vi tài liệu

Tài liệu trình bày cách tổ chức mã nguồn của Gluco tại thư mục Project01, mối liên hệ giữa các mô-đun và những đoạn mã tiêu biểu của các hàm chính. Nội dung hỗ trợ việc đọc mã, thuyết minh quá trình triển khai và xác định vị trí cần thay đổi khi bảo trì. Đây là tài liệu kỹ thuật bổ sung cho báo cáo dự án; các khái niệm nền tảng và kết quả thực nghiệm không được trình bày lặp lại một cách đầy đủ.

Những đoạn mã được lấy trực tiếp từ file Python hiện có, không viết lại thành mã giả. Mỗi đoạn đi kèm đường dẫn, tên hàm và khoảng dòng tại thời điểm biên soạn ngày 05/11/2026. Với hàm dài, tài liệu chỉ trích phần liên quan và ghi rõ phạm vi đã lược bỏ; các đoạn trích không thay thế toàn bộ file hoặc luôn có thể chạy độc lập. API key và nội dung file .env không được đưa vào tài liệu.

## 1.2. Cây thư mục chính

Cây dưới đây được rút gọn để tập trung vào mã nguồn, dữ liệu và artifact phục vụ hệ thống. Các thư mục môi trường ảo, cache, bản sao lưu và file tạm của cơ sở dữ liệu không được liệt kê chi tiết.

```text
Project01/
├── backend/
│   ├── app/
│   │   ├── main.py          # API va khoi tao dich vu
│   │   ├── config.py        # Cau hinh moi truong
│   │   ├── schemas.py       # Hop dong du lieu
│   │   ├── agents.py        # Graph dieu phoi hoi dap
│   │   ├── providers.py     # Gemini, schema, retry, budget
│   │   ├── rules.py         # Agent dua tren luat
│   │   ├── retrieval.py     # Embedding va tim kiem
│   │   ├── ingestion.py     # Nhap va chia tai lieu
│   │   ├── repositories.py  # Luu tru SQLite
│   │   ├── prediction.py    # CNN va suy luan
│   │   └── cli.py           # Lenh quan ly knowledge base
│   ├── scripts/            # Cong cu kiem tra/van hanh
│   ├── tests/              # Kiem thu tu dong
│   ├── pyproject.toml
│   └── constraints.lock
├── frontend/
│   ├── app.py              # Diem vao Streamlit
│   ├── prediction.py       # Form va ket qua du doan
│   ├── rendering.py        # Loc HTML khi hien thi
│   └── theme.py            # Giao dien sang/toi
├── knowledge/
│   ├── sources.yaml        # Danh muc nguon
│   └── faqs.json           # Cau hoi - tra loi co san
├── ml/
│   ├── train.py
│   ├── data/diabetes.csv
│   └── artifacts/
│       ├── model.pt
│       ├── metadata.json
│       └── history.json
├── evaluation/
│   ├── run.py
│   ├── questions.jsonl
│   └── rubric.md
├── data/
│   ├── metadata.sqlite3
│   ├── chroma/
│   ├── documents/
│   └── qa/
├── reports/
├── .streamlit/config.toml
├── .env.example
├── README.md
├── PLAN_DIABETES_MULTI_AGENT.md
└── IMPLEMENTATION_STATUS.md
```

## 1.3. Phân chia trách nhiệm giữa các thành phần

| Thành phần | Trách nhiệm | Dữ liệu trao đổi chính |
| --- | --- | --- |
| frontend/ | Giao diện Streamlit, điều hướng, hiển thị và nhập liệu | JSON qua REST; trạng thái phiên |
| backend/app/ | API, điều phối tác tử, truy xuất và suy luận | Schema Pydantic, evidence, phản hồi có cấu trúc |
| knowledge/ | Danh mục nguồn và đáp án dựa trên luật | sources.yaml; faqs.json |
| ml/ | Train CNN và đóng gói pipeline | CSV, trọng số, metadata, lịch sử train |
| evaluation/ | Bộ câu hỏi và chương trình đánh giá RAG | JSONL, rubric, kết quả các pipeline |
| backend/tests/ | Kiểm tra hành vi của các mô-đun | Fixture và các điều kiện xác nhận |
| backend/scripts/ | Công cụ kiểm tra và hỗ trợ vận hành | Báo cáo kiểm tra nguồn, Gemini và trình duyệt |
| data/ | Dữ liệu phát sinh khi hệ thống hoạt động | SQLite, chỉ mục Chroma, nội dung nguồn, bằng chứng QA |
| reports/ | Tài liệu dự án | Word, PDF, Markdown và hình minh họa |

Tầng giao diện không huấn luyện model và không trực tiếp truy vấn Chroma. FastAPI là điểm vào chung của các dịch vụ. Mô hình CNN đảm nhiệm phần tính xác suất; Gemini phục vụ các vai trò ngôn ngữ. Việc dùng chung giao diện không đồng nghĩa hai cơ chế thay thế trách nhiệm cho nhau.

# Chương 2: Vai trò các mô-đun và quan hệ phụ thuộc

## 2.1. Backend và lớp cấu hình

| File | Lớp hoặc hàm tiêu biểu | Vai trò |
| --- | --- | --- |
| backend/app/main.py | create_app() | Tạo FastAPI, đăng ký lifespan và các endpoint |
| backend/app/config.py | Settings; validate_live() | Đọc cấu hình, kiểm tra chế độ và chuẩn hóa đường dẫn |
| backend/app/schemas.py | ChatRequest; ChatResponse; Evidence; Draft; Review | Hợp đồng dữ liệu của API và workflow |
| backend/app/agents.py | AgentState; ChatEngine.chat() | Trạng thái dùng chung, điều phối và kết thúc lượt hỏi đáp |
| backend/app/providers.py | GeminiAdapter; StructuredProvider; Budget | Gọi Gemini, kiểm tra schema, retry và ngân sách |
| backend/app/rules.py | RuleBasedAgent | Khớp FAQ, kiểm tra nguồn và tạo phản hồi biên soạn sẵn |
| backend/app/retrieval.py | KnowledgeSearch | Tạo embedding, lập chỉ mục và tìm các đoạn liên quan |
| backend/app/ingestion.py | Ingestor; clean_html(); chunk_text() | Thu nhận, làm sạch, chia đoạn và cập nhật nguồn |
| backend/app/repositories.py | Repository | Làm việc với SQLite và lưu snapshot phản hồi |
| backend/app/prediction.py | PredictionRequest; PredictionService; build_cnn() | Kiểm tra thông số và suy luận xác suất từ CNN |
| backend/app/cli.py | main() | Các lệnh fetch, import, reindex-all và info |

Khi khởi động, create_app() tạo Repository, KnowledgeSearch, Ingestor, ChatEngine và PredictionService trong lifespan của ứng dụng. Những đối tượng này được lưu tại application.state để endpoint sử dụng. PredictionService chỉ nạp trọng số khi có yêu cầu phù hợp, trong khi KnowledgeSearch chuẩn bị thành phần embedding và vector store theo cấu hình khi khởi tạo.

Settings cung cấp các giới hạn như top_k, số vòng rà soát và thời gian chờ. Các trường cấu hình nhạy cảm được biểu diễn phù hợp và không đưa vào phản hồi cấu hình công khai. File .env.example mô tả các tên biến cần thiết; nội dung .env thực tế là dữ liệu cấu hình riêng của môi trường triển khai.

## 2.2. Giao diện người dùng

frontend/app.py là điểm vào Streamlit. File này tổ chức thanh bên, lựa chọn hội thoại, các trang Hỏi đáp, Đánh giá nguy cơ, Câu hỏi thường gặp, Tra cứu và Tài liệu. Hàm api() gọi HTTP tới backend, còn render_answer() hiển thị đáp án và trích dẫn. Dữ liệu dài hạn của hội thoại được đọc từ backend; session_state phục vụ trạng thái tương tác của phiên giao diện.

frontend/prediction.py cung cấp render_prediction(api), tạo biểu mẫu chỉ số sức khỏe và gửi yêu cầu đến /api/predictions. File frontend/theme.py định nghĩa theme_css() cho giao diện sáng/tối. File frontend/rendering.py cung cấp safe_markdown(), chuyển Markdown thành HTML rồi lọc bằng danh sách thẻ, thuộc tính và giao thức cho phép trước khi hiển thị.

Trên trang dự đoán, nút tìm hiểu cách đọc kết quả chỉ chuẩn bị một câu hỏi kiến thức chung và chuyển sang Hỏi đáp. Mã giao diện không tự gửi hồ sơ sức khỏe hoặc phần trăm đang hiển thị tới Gemini. Giới hạn tích hợp này được xác định trực tiếp từ cách cập nhật session_state và nội dung câu hỏi được tạo.

## 2.3. Tri thức, dữ liệu và artifact

knowledge/sources.yaml xác định tám URL CDC/NIDDK để thu nhận tài liệu. knowledge/faqs.json chứa câu hỏi chuẩn, aliases, các phát biểu của đáp án và tham chiếu đã đối chiếu. Hai loại file này có vai trò khác nhau: manifest nguồn phục vụ ingestion, còn danh mục FAQ phục vụ quyết định trả lời dựa trên luật.

Repository lưu các bảng documents, chunks, conversations và turns trong data/metadata.sqlite3. Nội dung nguồn được giữ trong data/documents; vector đặt tại data/chroma. Khi truy xuất, các đoạn không thuộc nguồn ready, sai phiên bản hoặc sai fingerprint bị loại. Snapshot trích dẫn của một lượt đã lưu không bị thay thế chỉ vì tài liệu hiện tại thay đổi.

ml/data/diabetes.csv là bản dataset đã được duyệt. Bộ ml/artifacts/ gồm model.pt, metadata.json và history.json. Metadata kết nối trọng số với thứ tự đặc trưng, đơn vị, tham số điền thiếu/chuẩn hóa, calibration và kết quả kiểm thử. Nhờ đó, việc nạp một model không chỉ là tải trọng số mà còn phải khôi phục đúng toàn bộ pipeline suy luận.

## 2.4. Kiểm thử và chương trình đánh giá

backend/tests/ chứa các kiểm thử cho hội thoại, ingestion, provider, FAQ, rendering và dự đoán. Chẳng hạn, test_prediction.py kiểm tra dữ liệu không hợp lệ, thiếu trường tùy chọn, artifact hỏng, sự tách biệt các tập và tính nhất quán sau khi nạp model. Các kiểm thử graph tập trung vào nhánh chuyển tiếp, budget và xử lý lỗi.

evaluation/run.py thực hiện so sánh baseline với multi-agent theo bộ questions.jsonl và quy tắc trong rubric.md. Đây là chương trình đánh giá hỏi đáp, khác với ml/train.py đánh giá mô hình CNN. Việc có sẵn runner không có nghĩa toàn bộ đánh giá live đã được thực hiện. Những script browser_smoke.py và browser_prediction_smoke.py kiểm tra thao tác trên giao diện thực, không thay thế việc chấm chất lượng nội dung.

# Chương 3: Các đoạn mã tiêu biểu của hàm chính

## 3.1. Tiếp nhận yêu cầu dự đoán tại API

Endpoint dự đoán là ví dụ về ranh giới giữa lớp giao tiếp và lớp nghiệp vụ. FastAPI kiểm tra cấu trúc yêu cầu theo PredictionRequest, sau đó chuyển đối tượng đã hợp lệ sang PredictionService. Khi artifact chưa sẵn sàng, lỗi nghiệp vụ được ánh xạ thành HTTP 503 để giao diện không nhận một con số thay thế.

**Đoạn mã 1. Tiếp nhận yêu cầu và ánh xạ lỗi dịch vụ**

Nguồn: backend/app/main.py · create_app.predict · dòng 90–95.

```python
@api.post("/api/predictions", response_model=PredictionResponse)
def predict(request: PredictionRequest):
    try:
        return api.state.predictor.predict(request)
    except PredictionUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
```

Đầu vào là thông số sức khỏe theo schema; đầu ra thông thường là PredictionResponse. Đoạn mã này không xử lý trực tiếp phép nhân ma trận hoặc gọi Gemini. Cách phân chia giúp dịch vụ suy luận có thể được kiểm tra độc lập với giao diện.

## 3.2. So khớp câu hỏi trong tác tử dựa trên luật

RuleBasedAgent.match() ưu tiên tìm theo faq_id nếu được cung cấp; nếu không, hàm dùng câu hỏi đã chuẩn hóa làm khóa. Một faq_id đi kèm nội dung không khớp bị từ chối. Việc kiểm tra này tránh dùng định danh của một FAQ để buộc hệ thống trả lời một câu hỏi khác.

**Đoạn mã 2. So khớp câu hỏi và định danh FAQ**

Nguồn: backend/app/rules.py · RuleBasedAgent.match · dòng 56–60.

```python
def match(self, message, faq_id=None):
    faq = self.by_id.get(faq_id) if faq_id else self.by_question.get(question_key(message))
    if faq_id and (faq is None or question_key(message) not in {question_key(q) for q in [faq.question, *faq.aliases]}):
        raise ValueError("Câu hỏi không khớp mục hỏi đáp đã chọn.")
    return faq
```

Kết quả của match() là một mục FAQ hoặc None. Hàm resolve() ở cùng mô-đun tiếp tục kiểm tra nguồn, mục, đoạn neo và content hash trước khi đáp án được sử dụng. Vì vậy, khớp câu hỏi mới là một điều kiện; trạng thái hợp lệ của evidence vẫn được kiểm tra riêng.

## 3.3. Truy xuất các đoạn tài liệu theo ngữ nghĩa

KnowledgeSearch.search() lấy trước các đoạn hợp lệ từ Repository, rồi truy vấn Chroma bằng embedding của câu hỏi đã mở rộng thuật ngữ. Giới hạn kết quả được lấy từ tham số hoặc cấu hình top_k. Nhánh semantic tiêu biểu được trích dưới đây; nhánh truy xuất phục vụ kiểm thử và bước ánh xạ sang Evidence nằm ngoài đoạn trích.

**Đoạn mã 3. Trích nhánh truy xuất semantic trong search()**

Nguồn: backend/app/retrieval.py · KnowledgeSearch.search · dòng 59–69.

```python
def search(self, query, topic=None, top_k=None):
    rows = self.repo.active_chunks(self.fingerprint, topic)
    if not rows:
        return []
    limit = top_k or self.settings.top_k
    if self.collection is not None:
        # Filter *before* ranking: stale vectors cannot crowd active documents out of top-k.
        result = self.collection.query(query_embeddings=self.model.encode([expanded(query)], normalize_embeddings=True).tolist(),
                                       ids=[r["id"] for r in rows], n_results=min(limit, len(rows)))
        by_id = {r["id"]: r for r in rows}
        ranked = [(by_id[cid], 1-float(dist)) for cid, dist in zip(result["ids"][0], result["distances"][0])]
```

Danh sách ids được truyền vào truy vấn giúp loại vector không còn phù hợp trước khi xếp hạng. Khoảng cách cosine được đổi thành điểm tương đồng bằng 1 − distance. Điểm này phục vụ thứ tự truy xuất, không phải xác suất một câu trả lời là đúng.

## 3.4. Xây dựng graph điều phối và kiểm tra trích dẫn

ChatEngine.chat() chứa các hàm lồng nhau theo từng vai trò, sau đó đăng ký chúng vào StateGraph. Các cạnh có điều kiện quyết định đi tiếp, làm rõ, rà soát hay dừng. Phần khai báo dưới đây biểu diễn luồng thực thi và nhánh baseline trong cùng cơ chế điều phối.

**Đoạn mã 4. Trích khai báo node và cạnh của graph**

Nguồn: backend/app/agents.py · ChatEngine.chat · dòng 162–173.

```python
graph = StateGraph(AgentState)
graph.add_node("coordinator", wrap("điều phối", "phân loại và viết lại câu hỏi", coordinator))
graph.add_node("retriever", wrap("tra cứu", "search_knowledge_base", retriever))
graph.add_node("answerer", wrap("hỏi đáp", "tạo claim có nguồn", answerer))
graph.add_node("verifier", wrap("kiểm chứng", "đối chiếu claim và evidence", verifier))
graph.add_node("review_round", lambda s: {"review_rounds": s["review_rounds"] + 1})
graph.add_edge(START, "coordinator")
graph.add_conditional_edges("coordinator", after_route)
graph.add_conditional_edges("retriever", after_retrieval)
graph.add_edge("answerer", END if request.pipeline == "baseline" else "verifier")
graph.add_conditional_edges("verifier", after_review)
graph.add_conditional_edges("review_round", lambda s: "retriever" if s["verdict"] == "retrieve_more" else "answerer")
```

Các hàm after_route(), after_retrieval() và after_review() xác định tên bước tiếp theo dựa trên trạng thái. Node review_round tăng bộ đếm trước khi quay lại retriever hoặc answerer. Ngân sách gọi provider và timeout được kiểm soát ở các thành phần liên quan, không được suy ra chỉ từ số node của graph.

Trước khi đánh giá bằng LLM, invalid_issues() kiểm tra rằng mỗi claim có nguồn và các định danh đều thuộc evidence đã truy xuất. Đây là kiểm tra tính hợp lệ cấu trúc của trích dẫn; sự hỗ trợ về nội dung vẫn cần bước verifier.

**Đoạn mã 5. Kiểm tra claim và định danh evidence**

Nguồn: backend/app/agents.py · ChatEngine.chat.invalid_issues · dòng 122–125.

```python
def invalid_issues(s):
    valid = {e.chunk_id for e in s["evidence"]}
    return [Issue(claim_id=c.claim_id, reason="Claim không có nguồn hoặc citation không thuộc evidence.", instruction="Sửa hoặc bỏ claim không được hỗ trợ.")
            for c in s["draft_claims"] if not c.evidence_ids or not set(c.evidence_ids) <= valid]
```

Hàm verifier() sử dụng kết quả kiểm tra này trước và sau đánh giá của mô hình. Tập định danh hợp lệ được xây từ trạng thái hiện tại, do đó claim không thể tự thêm một chunk_id ngoài kết quả truy xuất và được chấp nhận chỉ vì có dạng chuỗi hợp lệ.

## 3.5. Gọi Gemini với đầu ra có cấu trúc

GeminiAdapter.generate() là lớp chuyển đổi giữa workflow và Google GenAI SDK. Vai trò được ánh xạ sang system instruction; payload được chuyển sang JSON, còn schema Pydantic được chuyển thành JSON Schema. Đoạn dưới chỉ trích phần gọi API và đọc usage; các nhánh xử lý lỗi nằm phía sau trong hàm gốc.

**Đoạn mã 6. Trích phần gọi Gemini và đọc usage**

Nguồn: backend/app/providers.py · GeminiAdapter.generate · dòng 136–149.

```python
async def generate(self, role, payload, schema):
    from google.genai import errors, types

    try:
        response = await self.client.aio.models.generate_content(
            model=self.settings.gemini_model,
            contents=json.dumps(payload, ensure_ascii=False),
            config=types.GenerateContentConfig(system_instruction=PROMPTS[role] + BOUNDARY,
                response_mime_type="application/json", response_json_schema=schema.model_json_schema(),
                max_output_tokens=self.settings.llm_max_output_tokens,
                temperature=None if self.settings.gemini_model.startswith("gemini-3") else 0),
        )
        usage = response.usage_metadata
        return response.text or "", {"input_tokens": usage.prompt_token_count if usage else None,
```

StructuredProvider.generate_structured() bao quanh adapter để đặt timeout, kiểm tra đầu ra bằng Pydantic và giới hạn retry. Budget.reserve() tính số lần gọi trên toàn lượt, bao gồm cả lần sửa cấu trúc. Thiếu usage được giữ là None; không tạo một số token ước lượng rồi trình bày như dữ liệu đo được.

## 3.6. Khởi tạo kiến trúc Basic CNN

build_cnn() tách định nghĩa kiến trúc khỏi mã train và API. Cả ml/train.py và PredictionService đều gọi cùng hàm này, nhờ đó tránh viết hai phiên bản kiến trúc không tương thích giữa huấn luyện và triển khai.

**Đoạn mã 7. Định nghĩa kiến trúc Basic CNN**

Nguồn: backend/app/prediction.py · build_cnn · dòng 44–52.

```python
def build_cnn():
    """Notebook Basic CNN: (8,1), Conv32/64, pool2, Dense64, sigmoid logits."""
    import torch.nn as nn
    return nn.Sequential(
        nn.Conv1d(1, 32, 3, padding=1), nn.ReLU(),
        nn.Conv1d(32, 64, 3, padding=1), nn.ReLU(), nn.MaxPool1d(2),
        nn.Dropout(0.25), nn.Flatten(), nn.Linear(64 * 4, 64), nn.ReLU(),
        nn.Dropout(0.4), nn.Linear(64, 1),
    )
```

Hai lớp Conv1d xử lý đầu vào có dạng (N, 1, 8). Sau MaxPool1d, chiều dài còn bốn; 64 kênh tạo 256 phần tử khi Flatten. Lớp cuối trả một logit. Sigmoid không đặt trong Sequential vì huấn luyện dùng BCEWithLogitsLoss, còn xác suất hiển thị được tính sau bước hiệu chỉnh.

## 3.7. Tiền xử lý và suy luận xác suất

PredictionService.predict() sử dụng metadata đã nạp để giữ đúng thứ tự đặc trưng, điền thiếu và chuẩn hóa. Hàm không fit lại median hoặc scaler từ dữ liệu yêu cầu. Phần tính toán trọng tâm được trích dưới đây; đoạn tạo cảnh báo và xây PredictionResponse tiếp tục ở các dòng sau.

**Đoạn mã 8. Trích tiền xử lý, suy luận và calibration**

Nguồn: backend/app/prediction.py · PredictionService.predict · dòng 105–121.

```python
def predict(self, request: PredictionRequest):
    self._load()
    import numpy as np
    import torch
    meta = self.metadata
    raw = np.array([np.nan if v is None else v for v in request.values_in_order()], dtype=float)
    missing = np.isnan(raw)
    pre = meta["preprocessing"]
    filled = np.where(missing, pre["median"], raw)
    scaled = ((filled - pre["mean"]) / pre["scale"]).astype("float32")
    with torch.inference_mode():
        logit = float(self.model(torch.from_numpy(scaled).reshape(1, 1, 8)).item())
    calibration = meta["calibration"]
    z = np.clip(calibration["coefficient"] * logit + calibration["intercept"], -700, 700)
    probability = float(1 / (1 + np.exp(-z)))
    if not np.isfinite(probability):
        raise PredictionUnavailable("Không thể tính kết quả từ model hiện tại.")
```

Model được nạp ở chế độ eval trong _load(), còn inference_mode() tắt cơ chế theo dõi gradient cho phép suy luận. Hệ số calibration biến logit thành xác suất cuối; clip giới hạn miền số trước khi tính exp. Các bước tiếp theo ghi nhận trường được điền thay, chỉ số ngoài khoảng train và giới hạn quần thể dữ liệu.

## 3.8. Chuẩn bị dữ liệu khi huấn luyện

ml/train.py có hàm main() thực hiện đọc dataset, chia tập, train, calibration và xuất artifact. Đoạn tiền xử lý sau cho thấy median/scaler chỉ được fit trên train, trong khi test và calibration được tách bằng phân tầng theo nhãn.

**Đoạn mã 9. Trích chia tập và fit bộ tiền xử lý trên train**

Nguồn: ml/train.py · main · dòng 51–62.

```python
df = pd.read_csv(args.dataset)
if list(df.columns) != FEATURES + ["Outcome"] or not set(df.Outcome.unique()) <= {0, 1}:
    raise ValueError("Unexpected dataset schema")
X = df[FEATURES].astype(float).copy()
X[ZERO_AS_MISSING] = X[ZERO_AS_MISSING].replace(0, np.nan)
y = df.Outcome.to_numpy(dtype="float32")
indices = np.arange(len(df))
development, test = train_test_split(indices, test_size=0.2, stratify=y, random_state=args.seed)
trainval, calibration = train_test_split(development, test_size=0.2, stratify=y[development], random_state=args.seed + 1)
train, validation = train_test_split(trainval, test_size=0.2, stratify=y[trainval], random_state=args.seed + 2)
imputer = SimpleImputer(strategy="median").fit(X.iloc[train])
scaler = StandardScaler().fit(imputer.transform(X.iloc[train]))
```

Sau bước này, train dùng để tối ưu CNN; validation chọn epoch tốt nhất; calibration fit LogisticRegression trên logit; test báo cáo kết quả. metadata.json lưu chỉ mục từng tập, tham số tiền xử lý và hệ số hiệu chỉnh. Việc huấn luyện nằm ở chương trình riêng, không diễn ra khi người dùng bấm tính kết quả.

# Chương 4: Luồng thực thi và hướng dẫn đọc mã

## 4.1. Luồng hỏi đáp từ giao diện đến nguồn

Một lượt hỏi đáp bắt đầu tại frontend/app.py khi người dùng gửi câu hỏi. Hàm api() chuyển dữ liệu tới POST /api/chat. Endpoint gọi ChatEngine.chat(); tác tử dựa trên luật được kiểm tra trước khi vào graph. Nếu FAQ không được sử dụng, coordinator xác định hướng xử lý; retriever lấy evidence; answerer soạn claim; verifier kiểm tra và có thể yêu cầu sửa hoặc tìm thêm.

Khi lượt kết thúc, ChatResponse lưu trạng thái, đáp án, trích dẫn và thông tin theo dõi cần thiết. Repository.save_turn() ghi câu hỏi cùng JSON phản hồi; frontend đọc lại hội thoại và render_answer() hiển thị câu trả lời. Snapshot nguồn giúp người đọc mở đúng đoạn đã được dùng, kể cả khi tài liệu hiện tại có thay đổi.

## 4.2. Luồng dự đoán từ biểu mẫu đến kết quả

render_prediction() kiểm tra các trường bắt buộc và xác nhận phạm vi áp dụng trước khi gọi POST /api/predictions. PredictionRequest kiểm tra kiểu và miền giá trị ở backend. PredictionService._load() xác thực artifact, nạp trọng số và metadata khi cần; predict() thực hiện pipeline rồi trả xác suất cùng cảnh báo.

Kết quả được giữ trong session giao diện và không ghi vào lịch sử hội thoại. Nếu model thiếu hoặc hỏng, API trả lỗi dịch vụ; nếu yêu cầu sai schema, FastAPI từ chối đầu vào. Các giá trị kiểm tra trong schema là ràng buộc nhập liệu, không phải ngưỡng chẩn đoán. Kết quả thấp của mô hình không được dùng để loại trừ bệnh.

## 4.3. Xác định vị trí thay đổi khi mở rộng

| Nhu cầu thay đổi | Vị trí bắt đầu đọc | Điểm cần đối chiếu |
| --- | --- | --- |
| Bổ sung FAQ | knowledge/faqs.json; rules.py | Aliases, claim, hash và nguồn còn hợp lệ |
| Thêm nguồn tri thức | sources.yaml; ingestion.py | Allowlist, metadata, phiên bản và reindex |
| Điều chỉnh retrieval | retrieval.py; config.py | Model/revision, fingerprint, tokenizer và top_k |
| Đổi prompt hoặc schema tác tử | providers.py; schemas.py; agents.py | Hợp đồng đầu ra và các cạnh điều kiện |
| Đổi kiến trúc CNN | prediction.py; ml/train.py | Train lại, state_dict, preprocessing và metadata |
| Đổi trường nhập dự đoán | PredictionRequest; frontend/prediction.py | FEATURE order, đơn vị và tính tương thích dataset |
| Đổi bố cục hoặc màu giao diện | frontend/app.py; theme.py | Session, URL và khả năng đọc của nguồn |
| Đánh giá chất lượng hỏi đáp | evaluation/run.py; rubric.md | Tách development/held-out, evidence chuẩn và quota |

Tính nhất quán giữa các thành phần cần được giữ khi thay đổi. Ví dụ, đổi embedding phải đi kèm chỉ mục tương thích; đổi đặc trưng dự đoán phải đi kèm model đã train phù hợp; thay nguồn FAQ cần được đối chiếu lại thay vì chỉ đổi liên kết. Thay đổi giao diện đơn thuần không làm cho một model có thể nhận thêm thuộc tính chưa được huấn luyện.

## 4.4. Khởi chạy và kiểm tra

Chạy các lệnh sau tại thư mục Project01. Backend và frontend được mở ở hai terminal riêng; cấu hình Gemini phục vụ hỏi đáp tự do cần được chuẩn bị theo README của project.

```powershell
# Terminal 1: backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# Terminal 2: frontend
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.port 8501

# Kiem tra backend
.\.venv\Scripts\python.exe -m pytest backend/tests -q
```

Tài liệu này được đối chiếu từ mã nguồn, không chạy huấn luyện mới hoặc gọi Gemini để biên soạn. Để xác nhận hành vi sau một thay đổi, cần sử dụng các kiểm thử phù hợp với mô-đun đó. Kết quả kiểm thử phần mềm và chất lượng dự đoán hoặc trả lời là các loại bằng chứng khác nhau.

# Phụ lục: Bảng tra cứu mã nguồn trích dẫn

Bảng sau được tạo cùng quá trình trích mã. Số dòng có thể thay đổi sau khi chỉnh sửa codebase; tên file và tên hàm được giữ để hỗ trợ tìm lại bằng công cụ tìm kiếm.

| Đoạn mã | File | Hàm / phạm vi | Dòng |
| --- | --- | --- | --- |
| 1 | backend/app/main.py | create_app.predict | 90–95 |
| 2 | backend/app/rules.py | RuleBasedAgent.match | 56–60 |
| 3 | backend/app/retrieval.py | KnowledgeSearch.search | 59–69 |
| 4 | backend/app/agents.py | ChatEngine.chat | 162–173 |
| 5 | backend/app/agents.py | ChatEngine.chat.invalid_issues | 122–125 |
| 6 | backend/app/providers.py | GeminiAdapter.generate | 136–149 |
| 7 | backend/app/prediction.py | build_cnn | 44–52 |
| 8 | backend/app/prediction.py | PredictionService.predict | 105–121 |
| 9 | ml/train.py | main | 51–62 |
