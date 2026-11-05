# Mô hình dự đoán tiểu đường

Dataset `data/diabetes.csv` là bản sao nguyên vẹn của dataset người dùng đã duyệt tại `A5/diabetes/diabetes.csv`: 768 dòng, 8 đặc trưng, nhãn Outcome. SHA-256 được ghi trong `artifacts/metadata.json`.

Tái sử dụng kiến trúc **Basic CNN** trong `diabetes_improved_cnn.ipynb`, chuyển từ Keras sang PyTorch CPU có sẵn trong môi trường ứng dụng. Model được huấn luyện mới, không chuyển hoặc giả định có trọng số từ notebook. Có 22.849 tham số, đầu vào `(N,1,8)` thay cho Keras `(N,8,1)`; Conv32/64 → MaxPool2 → Dropout → Dense64 → Dropout → logit. Sigmoid nằm ở bước tính xác suất, dùng BCEWithLogitsLoss ổn định số khi train.

## Huấn luyện lại

Chạy ở thư mục gốc project:

```powershell
.\.venv\Scripts\python.exe -m pip install -c backend/constraints.lock -e './backend[prediction]'
.\.venv\Scripts\python.exe ml/train.py
```

Lệnh train ghi đè `ml/artifacts/` và cần khởi động lại backend để nạp phiên bản mới. Không train từ dữ liệu người dùng nhập. Không cần Gemini API key cho train/inference. Khi toàn ứng dụng thiếu key, dùng cấu hình kiểm thử backend hiện có; prediction không gọi provider.

## Tách dữ liệu và đánh giá

- 392 train, 99 validation để early stopping, 123 calibration để fit sigmoid logistic, 154 test để báo cáo.
- Đổi 0 thành thiếu ở Glucose/BloodPressure/SkinThickness/Insulin/BMI; fit median và StandardScaler **chỉ trên train**. Số lần mang thai bằng 0 hợp lệ.
- Adam 0,001, batch 32, tối đa 200 epoch, class weights theo train, patience 25, restore best weights; best epoch 19 trong lần chạy hiện tại.
- Calibration fit trên logits của tập calibration, không fit/tune trên test. Ngưỡng 0,5 chỉ dùng báo cáo phân loại; giao diện hiển thị xác suất, không gán nhãn chẩn đoán hay dải nguy cơ tự đặt.
- Test: ROC-AUC 0,7963; accuracy 0,7143; recall 0,5000; specificity 0,8300; AP 0,6657. Brier 0,1727 (trước calibration 0,1917); log loss 0,5144 (trước 0,5739). Đọc cả reliability diagram, không dùng riêng Brier để khẳng định calibration tốt.
- Recall tại ngưỡng 0,5 còn thấp: 27/54 mẫu dương tính bị bỏ sót. Không dùng kết quả thấp để loại trừ bệnh.
- Test dùng cùng dataset đã được xem kết quả trong notebook, không phải benchmark bên ngoài chưa từng quan sát. Chưa có external/clinical validation, chưa xác nhận cho người Việt; tách calibration làm giảm dữ liệu train nên không so trực tiếp với số đo notebook cũ.

`metadata.json` lưu feature order, đơn vị, median/mean/scale/min/max từ train, split indices, seed, hash dataset/weights, calibration, metrics, reliability diagram và giới hạn. `model.pt` chỉ chứa state_dict, tải bằng `weights_only=True`; service kiểm tra hash trước khi nạp. `history.json` lưu learning curve. Pipeline reload đã được đối chiếu xác suất với huấn luyện (sai số ≤ 1e-6).

## Đầu vào và API

`GET /api/predictions/model` trả trạng thái/phiên bản/metrics. `POST /api/predictions`:

```json
{"sex":"female","pregnancies":2,"glucose":120,"blood_pressure":70,"skin_thickness":25,"insulin":85,"bmi":28.5,"diabetes_pedigree_function":0.4,"age":35}
```

Phạm vi nữ từ 21 tuổi. Glucose là mg/dL sau 2h OGTT; BloodPressure là tâm trương mmHg; SkinThickness là nếp gấp da cơ tam đầu mm; Insulin là 2h microU/mL; BMI kg/m²; DPF là chỉ số số học của dataset, không phải cờ tiền sử gia đình.

Tuổi, pregnancies, glucose, BMI là bắt buộc; bốn chỉ số còn lại có thể null và sẽ điền trung vị với cảnh báo rõ. Không gửi 0 cho trường thiếu. Pydantic chặn NaN/inf, số âm, trường ngoài schema, tuổi ngoài phạm vi và giới không thuộc phạm vi. Giá trị ngoài khoảng train được cảnh báo. Thiếu/hỏng artifact trả HTTP 503; không tạo xác suất giả, không làm hỏng chat/health.

Không lưu hồ sơ vào SQLite hoặc gửi tới Gemini. Kết quả giữ trong session giao diện; nút hỏi đáp chỉ chuyển câu hỏi kiến thức chung, không kèm profile/xác suất. Muốn tải model mới cần restart backend. `P(Outcome=1)` không phải nguy cơ 5/10 năm hay chẩn đoán xác định.
