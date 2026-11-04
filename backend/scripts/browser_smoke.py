"""Exercise the actual Streamlit UI against the running API. Uses installed Edge, headless."""
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from app.config import ROOT


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    output = ROOT / "data/qa"
    output.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:8501", wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name="Gluco", exact=True).last).to_be_visible(timeout=30000)
        app = page.locator('[data-testid="stAppViewContainer"]')
        expect(app).to_have_css("background-color", "rgb(16, 27, 36)")
        page.get_by_role("button", name="☀️ Chế độ sáng", exact=True).click()
        expect(app).to_have_css("background-color", "rgb(255, 255, 255)")
        page.reload()
        expect(page.get_by_role("button", name="🌙 Chế độ tối", exact=True)).to_be_visible(timeout=30000)
        expect(app).to_have_css("background-color", "rgb(255, 255, 255)")
        assert not re.search(r"\bmock\b|mô phỏng|\bdemo\b|môn học|kiểm thử", page.locator("body").inner_text(), re.I)
        previous = parse_qs(urlparse(page.url).query).get("conversation", [None])[0]
        page.get_by_role("button", name="＋ Hội thoại mới").click()
        page.wait_for_function("previous => { const id = new URL(location.href).searchParams.get('conversation'); return id && id !== previous; }", arg=previous)
        expect(page.get_by_label("Câu hỏi của bạn")).to_be_visible()
        expect(page.locator('[data-testid="stChatMessage"]')).to_have_count(0)
        page.get_by_text("Tra cứu", exact=True).first.click()
        page.get_by_label("Từ khóa hoặc câu hỏi").fill("HbA1c là gì?")
        page.get_by_role("button", name="Tra cứu", exact=True).click()
        expect(page.get_by_role("button", name="Dùng câu hỏi này để hỏi đáp →")).to_be_visible(timeout=30000)
        page.get_by_role("button", name="Dùng câu hỏi này để hỏi đáp →").click()
        expect(page.get_by_label("Câu hỏi của bạn")).to_have_value("HbA1c là gì?")
        page.get_by_role("button", name="Gửi câu hỏi →").click()
        expect(page.get_by_text("Từ thư viện hỏi đáp", exact=True).last).to_be_visible(timeout=30000)
        sources = page.locator('details').filter(has_text="[S1]")
        expect(sources.last).to_be_visible()
        page.get_by_role("link", name="S1", exact=True).last.click()
        expect(page.get_by_role("link", name="Mở tài liệu gốc ↗").last).to_be_visible()
        expect(app).to_have_css("background-color", "rgb(255, 255, 255)")
        expect(page.locator('[data-testid="stChatMessage"] [data-testid="stText"] span').first).to_have_css("color", "rgb(24, 56, 62)")
        expect(sources.last.locator('[data-testid="stText"] span')).to_have_css("color", "rgb(24, 56, 62)")
        expect(sources.last.locator('summary')).to_have_css("background-color", "rgb(255, 255, 255)")
        page.screenshot(path=str(output / "chat-light.png"), full_page=True)
        page.get_by_label("Câu hỏi của bạn").fill("Bản nháp câu hỏi")
        page.get_by_role("button", name="🌙 Chế độ tối", exact=True).click()
        expect(app).to_have_css("background-color", "rgb(16, 27, 36)")
        expect(page.get_by_label("Câu hỏi của bạn")).to_have_value("Bản nháp câu hỏi")
        expect(page.locator('[data-testid="stChatMessage"] [data-testid="stText"] span').first).to_have_css("color", "rgb(228, 239, 243)")
        expect(page.get_by_role("button", name="Gửi câu hỏi →").locator('p')).to_have_css("color", "rgb(16, 36, 45)")
        page.screenshot(path=str(output / "chat.png"), full_page=True)
        page.get_by_text("Câu hỏi thường gặp", exact=True).first.click()
        expect(page.get_by_role("heading", name="Những câu hỏi thường gặp")).to_be_visible()
        question = "Tiền tiểu đường là gì?"
        entry = page.locator("details").filter(has_text=question)
        entry.locator("summary").click()
        expect(entry.get_by_text("Tiền tiểu đường là tình trạng", exact=False)).to_be_visible()
        entry.get_by_role("button", name="Hỏi câu này trong hội thoại").click()
        expect(page.get_by_text("Từ thư viện hỏi đáp", exact=True).nth(1)).to_be_visible(timeout=30000)
        page.reload()
        expect(page.get_by_text("Từ thư viện hỏi đáp", exact=True).nth(1)).to_be_visible(timeout=30000)
        assert not re.search(r"\bmock\b|mô phỏng|\bdemo\b|môn học|kiểm thử", page.locator("body").inner_text(), re.I)
        page.get_by_text("Tài liệu", exact=True).first.click()
        expect(page.get_by_role("heading", name="Nguồn tri thức")).to_be_visible()
        expect(page.get_by_text("Diabetes Tests and Diagnosis", exact=False).first).to_be_visible()
        page.screenshot(path=str(output / "documents.png"), full_page=True)
        assert not re.search(r"\bmock\b|mô phỏng|\bdemo\b|môn học|kiểm thử|TEST-ONLY", page.locator("body").inner_text(), re.I)
        assert not errors, errors
        browser.close()
    report = {"browser": "Microsoft Edge headless", "status": "passed", "checks": ["dark_default", "light_toggle", "theme_reload", "citation_theme", "draft_preserved_on_toggle", "professional_copy", "search", "search_to_chat", "rule_based_answer", "citations", "faq_catalog", "faq_to_chat", "history_reload", "documents", "hidden_test_data"], "page_errors": errors}
    (output / "browser_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
