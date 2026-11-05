"""Health form; profiles stay in this session and are not sent to the chat API."""
import streamlit as st


def render_prediction(api):
    st.subheader("Đánh giá nguy cơ tiểu đường")
    st.write("Nhập thông số sức khỏe để nhận ước lượng từ mô hình. Kết quả hỗ trợ tham khảo, không thay thế xét nghiệm và chẩn đoán.")
    st.info("Phạm vi áp dụng: nữ từ 21 tuổi. Mô hình được xây dựng từ dataset Pima; chưa được kiểm chứng trên dân số Việt Nam.")
    info = api("GET", "/predictions/model")
    if info is None:
        return
    st.caption("Glucose cần là kết quả sau 2 giờ nghiệm pháp dung nạp glucose (OGTT), không dùng thay bằng đường huyết lúc đói hoặc HbA1c.")
    with st.form("prediction_form"):
        applicable = st.checkbox("Tôi là nữ, từ 21 tuổi và hiểu phạm vi áp dụng của mô hình.")
        left, right = st.columns(2)
        with left:
            age = st.number_input("Tuổi (năm)", min_value=21, max_value=100, value=None, placeholder="Nhập tuổi")
            pregnancies = st.number_input("Số lần mang thai", min_value=0, max_value=30, value=None, placeholder="0 nếu chưa từng mang thai")
            glucose = st.number_input("Glucose sau 2 giờ OGTT (mg/dL)", min_value=1.0, max_value=1000.0, value=None, step=1.0, placeholder="Nhập kết quả xét nghiệm")
            bmi = st.number_input("BMI (kg/m²)", min_value=1.0, max_value=100.0, value=None, step=0.1, placeholder="Nhập BMI")
        with right:
            bp = st.number_input("Huyết áp tâm trương (mmHg) · tùy chọn", min_value=1.0, max_value=200.0, value=None, step=1.0, placeholder="Chỉ số dưới của huyết áp")
            skin = st.number_input("Nếp gấp da cơ tam đầu (mm) · tùy chọn", min_value=0.1, max_value=150.0, value=None, step=0.1, placeholder="Để trống nếu chưa có")
            insulin = st.number_input("Insulin sau 2 giờ (µU/mL) · tùy chọn", min_value=0.1, max_value=3000.0, value=None, step=1.0, placeholder="Để trống nếu chưa có")
            pedigree = st.number_input("Chỉ số phả hệ tiểu đường · tùy chọn", min_value=0.001, max_value=5.0, value=None, step=0.01, format="%.3f", placeholder="Để trống nếu chưa có",
                help="Diabetes Pedigree Function là chỉ số số học theo dataset, không phải lựa chọn có/không có người thân mắc bệnh.")
        st.caption("Các trường tùy chọn để trống sẽ được điền bằng trung vị từ tập huấn luyện. Nhập đủ chỉ số khi có thể. Không nhập số 0 để biểu thị thiếu dữ liệu.")
        submitted = st.form_submit_button("Tính kết quả", type="primary")
    if submitted:
        st.session_state.pop("prediction_result", None)
        if not applicable:
            st.error("Vui lòng xác nhận phạm vi áp dụng trước khi tính kết quả.")
        elif any(value is None for value in (age, pregnancies, glucose, bmi)):
            st.error("Cần nhập tuổi, số lần mang thai, glucose và BMI.")
        else:
            with st.spinner("Đang phân tích thông số…"):
                result = api("POST", "/predictions", json={"sex": "female", "age": age, "pregnancies": pregnancies,
                    "glucose": glucose, "bmi": bmi, "blood_pressure": bp, "skin_thickness": skin,
                    "insulin": insulin, "diabetes_pedigree_function": pedigree})
            if result:
                st.session_state.prediction_result = result
    result = st.session_state.get("prediction_result")
    if result:
        with st.container(border=True):
            st.caption("Kết quả của lần tính gần nhất. Nếu sửa thông số, hãy bấm Tính kết quả để cập nhật.")
            st.metric("Xác suất thuộc nhóm có tiểu đường theo mô hình", f"{result['probability']:.1%}")
            st.progress(result["probability"])
            st.write(result["interpretation"])
            for warning in result["warnings"]:
                st.warning(warning)
            st.caption("Xác suất đã được hiệu chỉnh trên tập dữ liệu riêng. Không phải dự báo nguy cơ trong 5 hoặc 10 năm.")
            st.write("Bạn có thể trao đổi kết quả với nhân viên y tế để được hướng dẫn đánh giá tiếp theo.")
            st.caption("Thông số được dùng để tính kết quả, không được ghi vào lịch sử hội thoại hoặc gửi tới Gemini.")
        if st.button("Tìm hiểu cách đọc kết quả trong Hỏi đáp →"):
            st.session_state.question_text = "Xác suất do mô hình dự đoán tiểu đường có ý nghĩa gì, khác chẩn đoán như thế nào và cần xét nghiệm gì để xác nhận?"
            st.session_state.next_page = "Hỏi đáp"
            st.rerun()
        if st.button("Xóa kết quả", key="clear_prediction"):
            st.session_state.pop("prediction_result", None)
            st.rerun()
    with st.expander("Thông tin mô hình và đánh giá"):
        st.write("Basic CNN · 8 đặc trưng · đầu ra được hiệu chỉnh bằng sigmoid logistic.")
        st.caption("Phiên bản: " + info["model_version"])
        st.write(f"Đánh giá trên {info['test_size']} mẫu kiểm thử, chưa có thẩm định lâm sàng hoặc kiểm chứng độc lập bên ngoài.")
        metrics = info["metrics"]
        a, b, c = st.columns(3)
        a.metric("ROC-AUC", f"{metrics['roc_auc']:.3f}")
        b.metric("Độ nhạy (ngưỡng 0,5)", f"{metrics['recall']:.1%}")
        c.metric("Độ đặc hiệu (ngưỡng 0,5)", f"{metrics['specificity']:.1%}")
