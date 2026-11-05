"""Run against local API :8000 and Streamlit :8501, using installed Edge."""
import json
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def main():
    output = ROOT / "data/qa"
    output.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1150})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:8501", wait_until="domcontentloaded")
        page.get_by_text("Đánh giá nguy cơ", exact=True).click(timeout=30000)
        expect(page.get_by_role("heading", name="Đánh giá nguy cơ tiểu đường")).to_be_visible()
        page.get_by_role("button", name="Tính kết quả", exact=True).click()
        expect(page.get_by_text("Vui lòng xác nhận phạm vi áp dụng trước khi tính kết quả.", exact=True)).to_be_visible()
        page.get_by_text("Tôi là nữ, từ 21 tuổi và hiểu phạm vi áp dụng của mô hình.", exact=True).click()
        expect(page.get_by_role("checkbox")).to_be_checked()
        page.get_by_role("button", name="Tính kết quả", exact=True).click()
        expect(page.get_by_text("Cần nhập tuổi, số lần mang thai, glucose và BMI.", exact=True)).to_be_visible()
        for name, value in [("Tuổi (năm)", "35"), ("Số lần mang thai", "2"),
                            ("Glucose sau 2 giờ OGTT (mg/dL)", "120"), ("BMI (kg/m²)", "28.5")]:
            page.get_by_role("spinbutton", name=name, exact=True).fill(value)
        page.get_by_role("button", name="Tính kết quả", exact=True).click()
        metric = page.locator('[data-testid="stMetricValue"]').first
        expect(metric).to_contain_text("%", timeout=30000)
        expect(page.get_by_text(re.compile("Một số chỉ số chưa có đã được điền"))).to_be_visible()
        value = metric.inner_text()
        assert not re.search(r"\bmock\b|mô phỏng|\bdemo\b|môn học", page.locator("body").inner_text(), re.I)
        page.screenshot(path=str(output / "prediction-dark.png"), full_page=True)
        page.get_by_role("button", name="☀️ Chế độ sáng", exact=True).click()
        expect(metric).to_have_text(value)
        expect(page.locator('[data-testid="stAppViewContainer"]')).to_have_css("background-color", "rgb(255, 255, 255)")
        page.screenshot(path=str(output / "prediction-light.png"), full_page=True)
        page.get_by_role("button", name="Tìm hiểu cách đọc kết quả trong Hỏi đáp →").click()
        expect(page.get_by_label("Câu hỏi của bạn")).to_be_visible(timeout=30000)
        draft = page.get_by_label("Câu hỏi của bạn").input_value()
        assert "chẩn đoán" in draft and "120" not in draft and value not in draft
        page.get_by_text("Đánh giá nguy cơ", exact=True).click()
        expect(metric).to_have_text(value)
        page.get_by_role("button", name="Xóa kết quả", exact=True).click()
        expect(page.get_by_role("button", name="Xóa kết quả", exact=True)).to_have_count(0)
        browser.close()
    assert not errors, errors
    report = {"required_fields": True, "population_confirmation": True, "real_prediction": True,
              "missing_data_warning": True, "theme_result_preserved": True, "professional_copy": True,
              "rag_handoff_without_profile": True, "clear_result": True, "page_errors": errors}
    (output / "prediction_browser_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
