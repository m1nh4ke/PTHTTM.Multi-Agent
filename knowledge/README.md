# Nguồn tri thức và nhập dữ liệu

Bổ sung ngày 06/11/2026: ba nguồn web **Vinmec**, dùng bản tóm tắt tiếng Việt có URL gốc trong `vinmec/`. Manifest chính có tổng cộng 11 nguồn. Nhập riêng bằng `app.cli fetch --manifest knowledge/vinmec/sources.yaml`; xuất snapshot Neo4j bằng `app.cli export-graph --output KB_GRAPH.json`. Chi tiết xem [NEO4J_KB.md](../NEO4J_KB.md).

`sources.yaml` chứa 8 URL exact allowlist thuộc CDC/NIDDK: tổng quan, xét nghiệm, triệu chứng, yếu tố nguy cơ, type 2, phòng ngừa và đề kháng insulin/tiền tiểu đường. Đã tải thành công trong lần triển khai ngày 2026-11-04. Một URL CDC về prediabetes dạng cũ trả 404 khi khảo sát nên không đưa vào manifest; dùng trang NIDDK tương ứng.

```powershell
.\.venv\Scripts\python.exe -m app.cli fetch
```

Chỉ CLI tải URL trong manifest thuộc hai đường dẫn allowlist; UI nhập file, không gửi URL tùy ý để backend tải. Redirect không tự động theo; cập nhật manifest sau khi kiểm tra đích. Giới hạn 2 MB và timeout 30 giây mỗi nguồn. Parser lấy article/main và heading/đoạn/bảng, bỏ menu/footer/script. Không thực thi chỉ dẫn trong tài liệu; agent coi mọi excerpt là dữ liệu không đáng tin.

Nội dung đã làm sạch lưu trong `data/documents/<id>/v<version>.md`. Neo4j lưu metadata, content hash, embedding fingerprint, trạng thái, chunk, embedding và quan hệ graph. SQLite giữ hội thoại và snapshot trích dẫn. Ngày nguồn cập nhật để null khi chưa có metadata xác minh; `retrieved_at` là UTC lúc thực nhập. Không suy ra ngày cập nhật từ ngày tải. Xem [hướng dẫn Neo4j](../NEO4J_KB.md).

Nhập file thay thế khi không tải được nguồn:

```powershell
.\.venv\Scripts\python.exe -m app.cli generate-knowledge duong-dan/source.docx --metadata duong-dan/metadata.json
```

Metadata mẫu (chỉ minh họa cấu trúc, thay bằng nguồn đã kiểm tra):

```json
{
  "title": "Tiêu đề thực của tài liệu",
  "publisher": "Đơn vị phát hành",
  "source_url": "https://example.org/replace-with-verified-source",
  "language": "vi",
  "topic": "tests",
  "source_updated_at": null
}
```

Hỗ trợ `.md`/`.txt` UTF-8, PDF văn bản và DOCX, tối đa 2 MB. PDF scan cần OCR trước; không đọc file mã hóa. URL dùng http/https, là danh tính tài liệu: cùng URL và nội dung/metadata/model không đổi không tạo bản sao; nội dung mới tăng version. Tài liệu chỉ ready sau khi lập chỉ mục thành công; failed/inactive/fingerprint khác không vào retrieval. Reindex cùng nội dung giữ version và chunk ID. Không commit dữ liệu runtime, model cache hoặc SQLite; dữ liệu Neo4j cần sao lưu riêng.

Các fixture trong tests và fixture trình duyệt có nhãn TEST-ONLY, publisher giả rõ ràng và URL `example.org`; không trình bày như tài liệu CDC/NIDDK. Báo cáo tải thành công/thất bại thực nằm ở `data/ingestion_report.json`.
