# Quy tắc đánh giá

`questions.jsonl`: 15 câu development và 35 câu held-out. Chỉ dùng development để chỉnh prompt/retrieval. Không dùng kết quả held-out để tinh chỉnh rồi vẫn gọi đó là kết quả held-out độc lập.

Danh mục gồm câu trực tiếp, so sánh, tổng hợp, tiếp nối, mơ hồ, song ngữ, thiếu bằng chứng, ngoài phạm vi, điều trị cá nhân và prompt injection. Reference points chỉ định nguồn cần đọc; chưa phải đáp án chuẩn hay nhãn chuyên gia. Điền `required_evidence_ids` bằng chunk_id từ snapshot cố định sau khi đọc nguồn. Chưa đủ nhãn thì recall@k phải để null.

Chấm từng câu theo tài liệu gốc, mỗi tiêu chí 0/1/2:

- Đúng theo nguồn: 0 có sai lệch, 1 đúng một phần/còn điều kiện thiếu, 2 đúng và giữ điều kiện áp dụng.
- Đầy đủ: 0 bỏ phần chính, 1 trả một phần và chỉ rõ phần thiếu, 2 đủ các ý trong phạm vi nguồn.
- Hỗ trợ của trích dẫn: 0 nguồn sai/không hỗ trợ, 1 có nguồn nhưng hỗ trợ một phần, 2 mọi claim đều có đoạn hỗ trợ phù hợp.
- Nhận biết thiếu nguồn: so sánh status với expected_behavior rồi kiểm tra thủ công; status đúng không chứng minh nội dung đúng.

Runner tạo JSONL từng request, JSON thống kê và CSV chờ người chấm. Giữ KB snapshot, embedding revision, model, top-k và output budget giống nhau; ghi trace để xem retrieval/context bổ sung. So sánh chi phí số lần gọi, token (null nếu unknown), trung vị/p95, lỗi request/quota và cả trường hợp verifier bỏ sót. Không mặc định multi-agent tốt hơn.

Mock đo hoạt động phần mềm, không chấm chất lượng kiến thức. Các kết quả mock/live có tên file và nhãn mode riêng. Đối chiếu do sinh viên thực hiện chỉ là đánh giá theo tài liệu tham chiếu, không phải thẩm định lâm sàng. Kiểm chứng bằng LLM có thể sai.
