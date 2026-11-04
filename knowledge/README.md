# Nguồn tri thức và nhập dữ liệu

`sources.yaml` chứa 8 URL exact allowlist thuộc CDC/NIDDK: tổng quan, xét nghiệm, triệu chứng, yếu tố nguy cơ, type 2, phòng ngừa và đề kháng insulin/tiền tiểu đường. Đã tải thành công trong lần triển khai ngày 2026-11-04. Một URL CDC về prediabetes dạng cũ trả 404 khi khảo sát nên không đưa vào manifest; dùng trang NIDDK tương ứng.

```powershell
.\.venv\Scripts\python.exe -m app.cli fetch
```

Chỉ CLI tải URL trong manifest thuộc hai đường dẫn allowlist; UI nhập file, không gửi URL tùy ý để backend tải. Redirect không tự động theo; cập nhật manifest sau khi kiểm tra đích. Giới hạn 2 MB và timeout 30 giây mỗi nguồn. Parser lấy article/main và heading/đoạn/bảng, bỏ menu/footer/script. Không thực thi chỉ dẫn trong tài liệu; agent coi mọi excerpt là dữ liệu không đáng tin.

Nội dung đã làm sạch lưu trong `data/documents/<id>/v<version>.md`. SQLite lưu metadata, content hash, embedding fingerprint, trạng thái và chunk. Ngày nguồn cập nhật để null khi chưa có metadata xác minh; `retrieved_at` là UTC lúc thực nhập. Không suy ra ngày cập nhật từ ngày tải. Citation được snapshot vào hội thoại để không mất khi cập nhật hoặc deactivate tài liệu.

Nhập file thay thế khi không tải được nguồn:

```powershell
.\.venv\Scripts\python.exe -m app.cli import duong-dan/source.md --metadata duong-dan/metadata.json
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

File `.md` hoặc `.txt`, UTF-8, tối đa 2 MB. URL dùng http/https, là danh tính tài liệu: cùng URL và nội dung/metadata/model không đổi không tạo bản sao; nội dung mới tăng version. Tài liệu chỉ ready sau khi lập chỉ mục thành công; failed/inactive/fingerprint khác không vào retrieval. Reindex cùng nội dung giữ version và chunk ID. Không commit dữ liệu runtime, model cache hoặc SQLite/Chroma.

Các fixture trong tests và fixture trình duyệt có nhãn TEST-ONLY, publisher giả rõ ràng và URL `example.org`; không trình bày như tài liệu CDC/NIDDK. Báo cáo tải thành công/thất bại thực nằm ở `data/ingestion_report.json`.
