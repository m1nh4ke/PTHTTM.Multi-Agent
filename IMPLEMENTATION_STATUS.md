# Tiến độ triển khai

## Bổ sung dự đoán tỷ lệ mắc bệnh — 2026-11-04

Phạm vi mới theo yêu cầu người dùng, bổ sung vào MVP hỏi đáp. Dataset `A5/diabetes/diabetes.csv` đã được người dùng chấp thuận; giữ nguyên bản sao 768 mẫu trong `ml/data/diabetes.csv`. Ứng dụng hiện nằm tại `Project01`; bản thay đổi đã được tích hợp sau kiểm thử, sao lưu file cũ trong `data/prediction_install_backup_20261104_165358/`.

| Milestone | Trạng thái | Bằng chứng |
| --- | --- | --- |
| P1 — Dataset và pipeline | Hoàn thành | 8 features, 0→missing đúng 5 cột; median/scaler fit train; lưu hash và feature order/units |
| P2 — Train CNN và calibration | Hoàn thành | Kiến trúc Basic CNN notebook chuyển Keras→PyTorch, train mới CPU; 22.849 tham số; split 392 train/99 validation/123 calibration/154 test; best epoch 19 |
| P3 — Artifact và API | Hoàn thành | `model.pt`, `metadata.json`, `history.json`; checksum + weights_only; lazy load; GET model/POST predictions, validation, missing/out-of-range warnings, 503 khi không sẵn sàng |
| P4 — Giao diện và hỏi đáp | Hoàn thành | Trang Đánh giá nguy cơ, 8 trường với đơn vị; xác nhận phạm vi; xác suất và cảnh báo; tối/sáng; xóa kết quả; chuyển câu hỏi chung sang RAG không gửi profile |
| P5 — Kiểm thử và tài liệu | Hoàn thành và đã tích hợp Project01 | 60 pytest passed; mypy 17 files passed (cache disabled do sandbox); pip check passed; Edge headless form/validation/prediction/theme/handoff/clear passed, zero page errors |

- Kết quả thực lần train mới: model `pima-basic-cnn-v1-8b887eebce50`; ROC-AUC **0,7963**, AP **0,6657**, accuracy **71,43%**, sensitivity **50%**, specificity **83%** tại ngưỡng 0,5. Confusion matrix `[[83,17],[27,27]]`.
- Brier trước/sau calibration **0,1917 → 0,1727**; log loss **0,5739 → 0,5144**. Có reliability diagram dạng số trong metadata; không khẳng định calibration tốt chỉ từ một score.
- Đã kiểm tra xác suất sau tải artifact khớp kết quả train ≤ 1e-6; train lặp lại cùng seed cho cùng hash trọng số. Không tái sử dụng số đo notebook để báo cáo model mới.
- Không có API key vẫn train/dự đoán được; API được kiểm thử bằng test provider, model dự đoán là CNN thật. Lần bổ sung này không gọi Gemini hoặc kiểm chứng live câu hỏi giải thích mới; chỉ kiểm tra chuyển câu hỏi chung vào chat.
- Giới hạn: 27/54 mẫu dương tính bị bỏ sót ở ngưỡng 0,5; không dùng kết quả thấp để loại trừ bệnh. Phạm vi dataset nữ Pima từ 21 tuổi, chưa xác nhận cho nam/người Việt. Không dự đoán thời hạn 5/10 năm, chưa thẩm định lâm sàng. Dataset/test đã từng được xem trong notebook; không gọi là benchmark ngoài độc lập.
- Không lưu profile vào SQLite/Gemini. Không dùng rule-based hay Gemini để tự tạo phần trăm; thiếu/hỏng artifact báo 503, chat/health vẫn hoạt động.
- Hướng dẫn: `ml/README.md`; browser report và ảnh `data/qa/prediction_browser_report.json`, `prediction-dark.png`, `prediction-light.png`.
- Kiểm chứng sau tích hợp tại Project01: **60 pytest passed**, pip check và compileall passed; Edge kiểm tra lại form/kết quả/dark-light/handoff/xóa, zero page errors. Backend thực khởi động thành công, `/api/health/ready` HTTP 200, live + semantic, 8 tài liệu ready; endpoint model HTTP 200 đúng phiên bản.
- Đã đăng ký lại editable package local sau khi project di chuyển; sửa duy nhất `EMBEDDING_CACHE_DIR` sang `./data/semantic-smoke/models` có sẵn, giữ nguyên API key và mọi dòng cấu hình khác. Không tải dependency mới hoặc gọi Gemini trong lần bổ sung này.

Cập nhật: **2026-11-04 (Asia/Saigon)**. Demo local; chưa deploy cloud hoặc bật billing.

## Giao diện sáng/tối

- [x] Mặc định tối trong cấu hình Streamlit và giao diện Gluco; nút ☀️ Chế độ sáng / 🌙 Chế độ tối ở thanh bên.
- [x] Bảng màu đồng bộ cho nền, chat, ô nhập, nút bấm, menu chọn, đoạn nguồn và trích dẫn. Trạng thái giao diện riêng theo phiên; giữ qua URL khi chuyển trang/tải lại/mở nguồn.
- [x] Edge headless xác nhận mặc định tối, chuyển sáng/tối, reload, mở trích dẫn vẫn giữ màu và không mất bản nháp khi chuyển. Đã kiểm tra màu chữ thực tế của chat/nguồn và nút gửi ở hai chế độ.
- [x] Frontend mypy và compileall thành công. Báo cáo `data/qa/browser_report.json`; ảnh `chat.png` (tối), `chat-light.png` (sáng).

## Cập nhật theo yêu cầu giao diện và Gemini

Yêu cầu mới thay thế lựa chọn giữ mock trước đó: ứng dụng chuyên nghiệp, không hiển thị nhãn demo/môn học/mock/mô phỏng; chat dùng Gemini + knowledge base, bổ sung RULE-BASED AGENT.

- [x] Giao diện Gluco gồm Hỏi đáp, Câu hỏi thường gặp, Tra cứu, Tài liệu; bỏ banner/bộ chọn kiểm thử, pipeline/token/trace khỏi luồng người dùng.
- [x] `knowledge/faqs.json`: 10 câu hỏi–trả lời tiếng Việt, aliases, citations và content hash nguồn đã đối chiếu. Rule-based agent khớp toàn câu; trả lời có nguồn, lưu snapshot, không gọi Gemini.
- [x] `/api/faqs`, `faq_id`, `answer_origin`, lọc `production_only` cho lịch sử và tài liệu. Lượt test provider cũ không bị đổi nhãn để trình bày như dữ liệu thật.
- [x] Nguồn FAQ inactive/đổi nội dung hoặc chưa index thì không dùng câu trả lời cố định. Danh sách thực tế có 10/10 mục sẵn sàng.
- [x] `.env` chuyển live + semantic, chọn `gemini-3.5-flash-lite`, pin embedding revision, tái sử dụng model cache local; giữ nguyên API key và thiết lập không liên quan. Đã reindex 8 nguồn thành 128 chunk trong DB chính.
- [x] Sửa structured output SDK từ `response_schema` sang `response_json_schema` để không gửi trường `additional_properties` sai định dạng lên Gemini. Đã gọi Gemini thật thành công.
- [x] Sửa topic filter: chỉ dùng mã chủ đề thực có trong KB; khi tra cứu trống, lần viết lại mở rộng chủ đề. Có regression test cho topic do model tự đặt.
- [x] Live RAG: câu “Những yếu tố nào có thể làm kết quả HbA1c không đáng tin cậy?” trả HTTP 200, answered, nguồn Gemini, 4 API attempts, 2 citations, verifier pass. `data/live_chat_smoke.json`.
- [x] Câu hỏi thiếu cơ chế giải thích trong evidence trả insufficient_evidence, không bịa phần thiếu. Lưu riêng `data/live_chat_missing_evidence.json`; không sửa verifier để ép trả lời.
- [x] 46 pytest tests passed; mypy không lỗi trong 14 file; compileall và pip check thành công. Edge headless qua tra cứu/chat/FAQ/citation/reload/nguồn và kiểm tra không có nhãn bị loại trên các trang.
- [x] Evaluation runner dùng `use_rules=false` cho cả baseline và multi-agent để câu trả lời có sẵn không làm lệch so sánh RAG.
- [ ] Chưa chạy/chấm trọn bộ đánh giá Gemini development/held-out; chưa gán gold chunk, đo recall@k hoặc kiểm toán quota/billing tài khoản. Smoke không bảo đảm đúng y khoa; chưa thẩm định lâm sàng.

README và kịch bản sử dụng đã cập nhật theo phiên bản hiện tại. Các mục bên dưới là nhật ký bàn giao phiên bản trước, giữ để truy vết các bước đã thực hiện.

## Nhật ký mốc bàn giao ban đầu

| Milestone | Trạng thái | Bằng chứng / giới hạn |
| --- | --- | --- |
| M0 — Khảo sát và khởi tạo | Hoàn thành | Backend/frontend khởi động, typed config, lockfile |
| M1 — KB và tìm kiếm | Hoàn thành chức năng | 8 nguồn thật; embedding CPU + Chroma 384 chiều; chất lượng mới smoke test |
| M2 — Baseline RAG | Hoàn thành code và mock | Gemini adapter có test SDK giả lập; generateContent thật chưa kiểm chứng |
| M3 — Hệ đa agent | Hoàn thành code và mock | Graph có conditional edges, phản hồi kiểm chứng, budget chung |
| M4 — Giao diện | Hoàn thành với API mock | Browser QA search → chat → nguồn/trace, follow-up/reload, import/deactivate |
| M5 — Kiểm tra và bàn giao | Hoàn thành phần local/mock; còn đánh giá live | 37 tests, mypy, compileall, pip check, build backend; bộ 50 câu và runner |

Chưa đánh dấu toàn bộ Definition of Done: chưa sinh nội dung Gemini thật, so sánh chất lượng live, gán gold chunk hoặc chấm y khoa.

## M0 — Khảo sát và khởi tạo

- [x] Đọc toàn bộ kế hoạch và kiểm tra AGENTS.md áp dụng (không có).
- [x] Ban đầu chỉ có kế hoạch và `.env`; `git status` báo chưa phải Git repository. Giữ nguyên file người dùng, không tự tạo commit/reset.
- [x] Streamlit theo bảng stack mục 3. Hình React và cây package.json không đồng nhất với bảng stack; không tạo Node/Spring Boot không cần thiết.
- [x] Typed settings, `.env.example`, `.gitignore`, `backend/constraints.lock` khóa phiên bản trên Windows x64/Python 3.14.3.
- [x] FastAPI tại 127.0.0.1:8000, Streamlit tại 127.0.0.1:8501 khởi động; readiness ready và frontend HTTP 200.
- [x] Hỗ trợ alias `GOOGLE_GEMINI_API_KEY` hiện có. Không in key hoặc đưa vào public config; `.env` không bị sửa.
- [x] Áp dụng Sites cho workflow giao diện local; không tạo/publish Site.

## M1 — Knowledge base và tìm kiếm

- [x] SQLite schema v1: documents/chunks/conversations/turns, khóa ngoại/index; Chroma collection tách theo fingerprint model/revision.
- [x] Manifest 8 URL exact allowlist CDC/NIDDK; CLI fetch/import/reindex-all/info.
- [x] Nhập `.md/.txt` UTF-8 kèm metadata typed; tối đa 2 MB; timeout fetch 30 giây; không theo redirect/tải URL tùy ý qua UI.
- [x] Parser article/main giữ heading/đoạn/bảng, bỏ menu/footer/script. Đã sửa selector `.syndicate` của CDC vốn chứa nội dung chính.
- [x] Content hash/version, trạng thái indexing/ready/failed/inactive; chỉ ready sau index; reindex idempotent và lưu nội dung theo version.
- [x] Backend lọc ready/current version/topic/fingerprint. Semantic Chroma lọc ID hợp lệ trước top-k để vector cũ không chen vào kết quả.
- [x] Tải thành công cả 8 nguồn thật. Báo cáo `data/ingestion_report.json`; năm trang NIDDK chạy lại unchanged, ba trang CDC nhập thành công sau sửa parser. Unit test kiểm tra nhập lặp không nhân bản.
- [x] Embedding thật: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, Apache-2.0, CPU, **384 chiều**, cửa sổ **128 token**.
- [x] Smoke thật: **8 tài liệu, 128 chunk**; HbA1c tiếng Việt/Anh tìm mục A1C; nguy cơ/lối sống có kết quả; inactive filter và reindex idempotency qua kiểm tra. Báo cáo `data/semantic_smoke.json`, DB riêng `data/semantic-smoke`.
- [ ] Chưa có recall@k với gold chunk đầy đủ; không coi smoke là đánh giá toàn bộ chất lượng semantic.

Quyết định: chunk bám giới hạn tokenizer 128 token, overlap 12 từ, nhỏ hơn mục tiêu 300–600 token vì model có cửa sổ nhỏ. Trọng số float32 đo được 470,615,040 byte (~449 MiB); chưa đo peak RAM. README nêu khoảng 2 GB RAM trống như ước lượng.

Mặc định `lexical_mock` chạy không tải model: tìm từ khóa có bảng tương đương, không phải embedding. Mock LLM và semantic có thể bật độc lập; live bắt buộc semantic/revision. Không dùng vector ngẫu nhiên hoặc fallback âm thầm.

## M2 — Baseline RAG

- [x] Provider interface, Google GenAI adapter chính thức và deterministic mock riêng; validate output Pydantic.
- [x] Baseline: scope gate deterministic + retrieval + **một lượt sinh**, không verifier, `verification=not_applicable`.
- [x] Claim/citation ID chỉ ánh xạ từ evidence backend đã lấy; snapshot giữ URL/title/publisher/section/excerpt/chunk/document/version.
- [x] Nguồn cập nhật/deactivate không sửa citation hội thoại cũ.
- [x] Thiếu KB, live thiếu key/model/semantic, auth/quota/network/timeout/schema có lỗi rõ; không trả traceback/secret cho frontend.
- [x] SDK adapter test giả lập request/schema/usage và lỗi 400/401/403/429/503, không coi là live smoke.
- [x] Key hiện có gọi được API **liệt kê** model. Embedding metadata/revision/license đã kiểm tra qua Hugging Face API. `data/external_checks.json`.
- [ ] Chưa gọi Gemini generateContent, theo lựa chọn giữ mock của người dùng. Chưa chọn `GEMINI_MODEL` hoặc xác minh free quota/billing tài khoản. Liệt kê model không bảo đảm quyền/quota sinh nội dung.

## M3 — Hệ đa agent

- [x] LangGraph bốn vai trò với prompt/schema/tool boundary riêng; shared state có request/conversation/history/evidence/claims/issues/verdict/review/trace/errors.
- [x] Coordinator quyết định retrieve/clarify/stop; scope gate/clarification không chạy mọi agent.
- [x] Retrieval tool deterministic; viết lại truy vấn tối đa một lần khi trống hoặc cần tìm thêm.
- [x] Verifier kiểm tra citation bằng code trước/sau LLM; conditional edges quay lại answerer/retriever, không chạy cứng một lượt.
- [x] Budget chung tối đa 10 attempt (gồm retry/sửa schema), tối đa 2 vòng review; timeout provider/toàn lượt. Retry tạm thời tối đa một lần, tôn trọng Retry-After; auth không retry.
- [x] Fixture pass/revise/retrieve_more/insufficient/error/always_retrieve/invalid_citation đã qua test. Hết budget/thời gian không xuất bản nháp chưa đạt.
- [x] Lịch sử tối đa sáu lượt, cắt độ dài, tách conversation; tiếp nối dùng standalone question trước. History không là nguồn y khoa.
- [x] Trace ghi thao tác/verdict ngắn/số đoạn/claim/duration/attempt, không chain-of-thought; usage thiếu một phần hoặc không biết để null.
- [x] Mock luôn có nhãn trong UI/nội dung/export; không giả `verification=pass` như live, verdict mô phỏng nằm riêng ở `mock_verdict`.
- [ ] Chưa kiểm tra chất lượng phân loại/tổng hợp/hỗ trợ từng claim hoặc lỗi bỏ sót verifier với Gemini thật.

## M4 — Giao diện

- [x] Streamlit tiếng Việt: chat, hội thoại, nguồn/trace, search lọc topic, import/reindex/deactivate.
- [x] Gọi REST thật, không hardcode nguồn/hoạt động agent trong luồng chính.
- [x] Markdown qua allowlist sanitizer; citation mở đúng panel theo request/conversation; URL nguồn chỉ http/https. Không render HTML thô từ LLM/tài liệu.
- [x] Loading/empty/error/mạng/quota, giữ câu hỏi sau lỗi, mode/model/retrieval và export JSON có snapshot.
- [x] Sửa lỗi sidebar chọn nhảy hội thoại khi rerun; callback và URL conversation giữ đúng lịch sử.
- [x] Edge headless thực: search → chat, citation, trace, follow-up, reload, documents, import/deactivate, không page error. Báo cáo `data/qa/browser_report.json`; ảnh `chat.png`, `documents.png`.
- [x] Fixture UI `TEST-ONLY: kiểm thử trình duyệt` được **inactive**; 8 nguồn thật vẫn ready. Fixture không được trình bày như nguồn CDC/NIDDK.

## M5 — Kiểm tra và bàn giao

- [x] **37 tests passed**: idempotency/version/inactive/fingerprint, index failure, citation/snapshot, graph branches/budget, retry/schema/timeout, context isolation, config/secret redaction, sanitizer và SDK adapter.
- [x] `mypy`: no issues in 13 source files; `compileall`: thành công; `pip check`: không dependency hỏng.
- [x] Build backend sdist/wheel thành công, artifacts `data/dist`. Wheel chỉ là backend; dùng repo đầy đủ cho demo.
- [x] Streamlit dùng Python nên TypeScript/Node production build không áp dụng. Đã chạy typecheck/compile Python và browser QA, không tuyên bố npm build.
- [x] Bộ **50 câu**: 15 development, 35 held-out, ID duy nhất, group/history/expected/source references/split/notes.
- [x] Runner baseline/multi-agent cùng KB snapshot/settings, tên kết quả riêng theo mode/split; median/p95/attempt/token/quota/error và CSV chờ chấm; recall null khi chưa có nhãn.
- [x] Development mock chạy 15 câu × 2 pipeline, không request/quota error. `evaluation/results/mock_development*.json*`; đây chỉ là kiểm tra luồng, không đánh giá model.
- [x] README, hướng dẫn nguồn/nhập file, demo script và rubric đã có; lệnh/đường dẫn khớp mã nguồn.
- [ ] Chưa gán gold chunk cho toàn bộ bộ câu hỏi; reference points là chỉ dẫn đọc nguồn, chưa là đáp án được người chấm xác nhận.
- [ ] Chưa chạy/chấm held-out với model thật hoặc so sánh chất lượng baseline/multi-agent live. Không kết luận multi-agent tốt hơn, chưa thẩm định lâm sàng. Kiểm chứng LLM vẫn có thể sai.

Warning đã thấy: LangSmith deprecate `asyncio.iscoroutinefunction` trên Python 3.14; test vẫn qua. Hugging Face cảnh báo symlink Windows và đổi tên hàm dimension; không ảnh hưởng smoke. Không bật quyền admin để xử lý warning.

## Các lệnh đã thực chạy

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe -m mypy --config-file backend/pyproject.toml backend/app frontend
.\.venv\Scripts\python.exe -m compileall -q backend/app frontend evaluation backend/scripts
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m build backend --outdir data/dist --no-isolation
.\.venv\Scripts\python.exe -m app.cli fetch
.\.venv\Scripts\python.exe backend/scripts/check_external.py
.\.venv\Scripts\python.exe backend/scripts/semantic_smoke.py
.\.venv\Scripts\python.exe backend/scripts/browser_smoke.py
.\.venv\Scripts\python.exe evaluation/run.py --split development
```

Hướng dẫn cho lần mở rộng live sau này, khi người dùng yêu cầu: chọn GEMINI_MODEL có quyền/quota phù hợp, bật live + semantic/revision theo README, reindex và restart backend; smoke “HbA1c là gì?”, kiểm tra mode/citation/usage/trace. Chạy development, chốt config rồi chạy held-out và chấm theo rubric. Không đưa key vào báo cáo/frontend/log.

Server chạy tạm để kiểm tra; lệnh khởi động lại trong README. Runtime DB/model/cache/reports được gitignore. Kế hoạch gốc và `.env` không bị sửa.
