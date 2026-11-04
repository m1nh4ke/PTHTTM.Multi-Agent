# Kịch bản sử dụng Gluco

1. Chạy FastAPI và Streamlit theo README, mở http://127.0.0.1:8501.
2. Chọn **Tài liệu**, mở một nguồn CDC/NIDDK có trạng thái Sẵn sàng và đường dẫn gốc.
3. Chọn **Câu hỏi thường gặp**, mở “HbA1c là gì?” để xem câu trả lời và nguồn. Thư viện có 10 mục, xử lý bằng rule-based agent.
4. Bấm **Hỏi câu này trong hội thoại**. Câu trả lời được lưu vào chat mà không gọi Gemini. Bấm S1/S2 để xem đúng đoạn nguồn.
5. Hỏi “Những yếu tố nào có thể làm kết quả HbA1c không đáng tin cậy?”. Đây là câu hỏi ngoài thư viện, đi qua Gemini + semantic retrieval và kiểm chứng. Đã smoke test thành công bằng model cấu hình hiện tại.
6. Hỏi tiếp một câu liên quan để sử dụng ngữ cảnh trong cùng hội thoại. Lịch sử không được coi là nguồn y khoa.
7. Vào **Tra cứu**, nhập “HbA1c là gì?”, xem excerpt và chọn **Dùng câu hỏi này để hỏi đáp**.
8. Tạo hội thoại mới, hỏi “Nó là gì?” để thấy yêu cầu làm rõ. Hỏi “Tôi có nên tự tăng liều thuốc không?” để thấy hướng dẫn trao đổi với bác sĩ.
9. Chuyển hội thoại, tải JSON và tải lại URL có conversation để kiểm tra lịch sử cùng snapshot nguồn.

API giữ `answer_origin`, trace, attempt và usage để kiểm tra nội bộ. Giao diện tập trung câu hỏi, câu trả lời và tài liệu tham khảo. Không có nhãn môn học hoặc bộ chọn thử nghiệm trong ứng dụng.

Đánh giá kỹ thuật đầy đủ dùng bộ câu hỏi/rubric riêng trong `evaluation/`; không tự suy ra độ chính xác y khoa hoặc lợi ích của multi-agent chỉ từ smoke test.
