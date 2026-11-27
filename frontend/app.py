import json
from html import escape
import os
import sys
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontend.rendering import safe_markdown
from frontend.theme import theme_css
from frontend.prediction import render_prediction

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
API = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
st.set_page_config(page_title="Gluco · Kiến thức tiểu đường", page_icon="💬", layout="wide")
appearance = st.session_state.get("appearance", st.query_params.get("theme", "dark"))
appearance = appearance if appearance in {"light", "dark"} else "dark"
st.session_state.appearance = appearance
st.html(theme_css(appearance))


def toggle_appearance():
    st.session_state.appearance = "light" if st.session_state.appearance == "dark" else "dark"
    st.query_params["theme"] = st.session_state.appearance


with st.sidebar:
    st.header("Gluco")
    st.caption("Trợ lý kiến thức tiểu đường")
    st.button("☀️ Chế độ sáng" if appearance == "dark" else "🌙 Chế độ tối",
              on_click=toggle_appearance, key="appearance_toggle", width="stretch")


def api(method, path, **kwargs):
    try:
        response = httpx.request(method, API + "/api" + path, timeout=130, **kwargs)
        data = response.json()
        if not response.is_success and "answer_markdown" not in data:
            detail = data.get("detail", "Không hoàn thành được thao tác.")
            st.error("Thông số chưa hợp lệ. Vui lòng kiểm tra các giá trị đã nhập." if isinstance(detail, list) else detail)
            return None
        return data
    except (httpx.RequestError, ValueError):
        st.error("Không thể kết nối dịch vụ lúc này. Vui lòng thử lại sau.")
        return None


def render_answer(response):
    if response.get("mode") != "live" and response.get("answer_origin") != "rule_based":
        return
    if response.get("answer_origin") == "rule_based":
        st.caption("Từ thư viện hỏi đáp")
    rendered = safe_markdown(response["answer_markdown"])
    for source in response["citations"]:
        token = response["request_id"] + "-" + source["citation_id"]
        rendered = rendered.replace(f'href="#source-{source["citation_id"]}"',
                                    f'href="?conversation={response["conversation_id"]}&amp;source={token}&amp;theme={appearance}"')
    st.html(rendered)
    for source in response["citations"]:
        token = response["request_id"] + "-" + source["citation_id"]
        with st.expander(f"[{source['citation_id']}] {source['title']} · v{source['document_version']}", expanded=st.query_params.get("source") == token):
            st.caption(source["section"] + " · " + source["publisher"])
            st.text(source["excerpt"])
            st.link_button("Mở tài liệu gốc ↗", source["source_url"])


st.title("Gluco")
st.caption("Kiến thức tiểu đường, gần gũi và có nguồn tham khảo.")
config = api("GET", "/config/public")
if config is None:
    st.stop()
faqs = api("GET", "/faqs") or []

with st.sidebar:
    if "next_page" in st.session_state:
        st.session_state["page_choice"] = st.session_state.pop("next_page")
    page = st.radio("Điều hướng", ["Hỏi đáp", "Đánh giá nguy cơ", "Câu hỏi thường gặp", "Tra cứu", "Tài liệu"], key="page_choice", label_visibility="collapsed")
    st.divider()
    conversations = api("GET", "/conversations?production_only=true") or []
    if st.button("＋ Hội thoại mới", width="stretch"):
        created = api("POST", "/conversations")
        if created:
            st.session_state.conversation_id = created["id"]
            st.session_state.conversation_choice = created["id"]
            st.query_params["conversation"] = created["id"]
            st.query_params.pop("source", None)
            st.rerun()
    if conversations:
        ids = [c["id"] for c in conversations]
        titles = {c["id"]: c["title"] for c in conversations}
        requested = st.query_params.get("conversation")
        if "conversation_id" not in st.session_state:
            st.session_state.conversation_id = requested if requested in ids else ids[0]
        current = st.session_state.conversation_id
        if current not in ids:
            current = ids[0]
            st.session_state.conversation_id = current
        if st.session_state.get("conversation_choice") not in ids:
            st.session_state.conversation_choice = current

        def select_conversation():
            st.session_state.conversation_id = st.session_state.conversation_choice
            st.query_params["conversation"] = st.session_state.conversation_id
            st.query_params.pop("source", None)

        st.selectbox("Hội thoại đã lưu", ids, format_func=lambda cid: titles[cid], key="conversation_choice", on_change=select_conversation)

if page == "Hỏi đáp":
    st.subheader("Bạn muốn tìm hiểu điều gì?")
    st.write("Đặt câu hỏi về tiểu đường, xét nghiệm và lối sống. Gluco giúp bạn tìm câu trả lời cùng tài liệu tham khảo.")
    if "conversation_id" not in st.session_state:
        created = api("POST", "/conversations")
        if created:
            st.session_state.conversation_id = created["id"]
            st.query_params["conversation"] = created["id"]
        else:
            st.stop()
    conversation = api("GET", "/conversations/" + st.session_state.conversation_id + "?production_only=true")
    if conversation:
        for turn in conversation["turns"]:
            with st.chat_message("user"):
                st.text(turn["question"])
            with st.chat_message("assistant"):
                render_answer(turn["response"])
        if conversation["turns"]:
            export = {"title": conversation["title"], "messages": [{"question": t["question"], "answer": t["response"]["answer_markdown"], "sources": t["response"]["citations"]} for t in conversation["turns"]]}
            st.download_button("Tải hội thoại", json.dumps(export, ensure_ascii=False, indent=2), file_name="hoi-thoai.json", mime="application/json")
    suggestions = ["HbA1c là gì?", "Tiền tiểu đường là gì?", "Có thể phòng ngừa tiểu đường type 2 như thế nào?"]
    for column, suggestion in zip(st.columns(3), suggestions):
        if column.button(suggestion, width="stretch"):
            st.session_state.question_text = suggestion
    with st.form("chat_form", clear_on_submit=False):
        question = st.text_area("Câu hỏi của bạn", key="question_text", max_chars=4000, height=100, placeholder="Bạn muốn tìm hiểu gì về bệnh tiểu đường?")
        submitted = st.form_submit_button("Gửi câu hỏi →", type="primary", disabled=config["mode"] != "live")
    if config["mode"] != "live":
        st.info("Tính năng trả lời tự do chưa sẵn sàng. Bạn có thể xem thư viện câu hỏi thường gặp.")
    if submitted and question.strip():
        with st.spinner("Đang xử lý câu hỏi và đối chiếu nguồn…"):
            response = api("POST", "/chat", json={"conversation_id": st.session_state.conversation_id, "message": question})
        if response:
            st.rerun()

elif page == "Đánh giá nguy cơ":
    render_prediction(api)

elif page == "Câu hỏi thường gặp":
    st.subheader("Những câu hỏi thường gặp")
    st.write("Tìm nhanh câu trả lời về tiểu đường, dấu hiệu, xét nghiệm và phòng ngừa.")
    term = st.text_input("Tìm câu hỏi", placeholder="Nhập chủ đề hoặc câu hỏi…")
    category = st.selectbox("Nhóm câu hỏi", ["Tất cả"] + sorted({item["category"] for item in faqs}))
    matching = [item for item in faqs if (category == "Tất cả" or item["category"] == category)
                and term.casefold() in (item["question"] + " " + item["answer_markdown"]).casefold()]
    if not matching:
        st.info("Chưa tìm thấy câu hỏi phù hợp. Bạn có thể đặt câu hỏi ở mục Hỏi đáp.")
    for item in matching:
        with st.expander(item["question"]):
            faq_html = safe_markdown(item["answer_markdown"])
            for source in item["citations"]:
                faq_html = faq_html.replace(f'href="#source-{source["citation_id"]}"', f'href="{escape(source["source_url"], quote=True)}"')
            st.html(faq_html)
            for source in item["citations"]:
                st.link_button("Nguồn: " + source["title"], source["source_url"])
            if st.button("Hỏi câu này trong hội thoại", key="ask_faq_"+item["id"], disabled=not item["available"]):
                cid = st.session_state.get("conversation_id")
                if not cid:
                    created = api("POST", "/conversations")
                    cid = created["id"] if created else None
                if cid:
                    result = api("POST", "/chat", json={"conversation_id": cid, "message": item["question"], "faq_id": item["id"]})
                    if result:
                        st.session_state.conversation_id = cid
                        st.query_params["conversation"] = cid
                        st.session_state.next_page = "Hỏi đáp"
                        st.rerun()

elif page == "Tra cứu":
    st.subheader("Tìm trong tài liệu đã chọn lọc")
    documents = api("GET", "/documents?production_only=true") or []
    topics = sorted({d["topic"] for d in documents if d["status"] == "ready"})
    with st.form("search_form"):
        query = st.text_input("Từ khóa hoặc câu hỏi", max_chars=4000)
        topic = st.selectbox("Chủ đề", ["Tất cả"] + topics)
        submitted = st.form_submit_button("Tra cứu", type="primary")
    if submitted and query.strip():
        with st.spinner("Đang tìm đoạn tài liệu…"):
            found = api("POST", "/search", json={"query": query, "topic": None if topic == "Tất cả" else topic})
        st.session_state.search_result = found
        st.session_state.search_query = query
    found = st.session_state.get("search_result")
    if found:
        if not found["evidence"]:
            st.info("Chưa tìm thấy đoạn phù hợp. Kiểm tra tài liệu ready hoặc nhập thêm nguồn ở trang Tài liệu.")
        for evidence in found["evidence"]:
            with st.container(border=True):
                st.markdown("**" + evidence["title"].replace("*", "") + "**")
                st.caption(f"{evidence['publisher']} · {evidence['section']} · v{evidence['document_version']}")
                st.text(evidence["excerpt"])
                st.link_button("Mở nguồn ↗", evidence["source_url"])
        if found["evidence"] and st.button("Dùng câu hỏi này để hỏi đáp →"):
            st.session_state.question_text = st.session_state.search_query
            st.session_state.next_page = "Hỏi đáp"
            st.rerun()

else:
    st.subheader("Nguồn tri thức")
    if config.get("knowledge_backend") == "neo4j":
        stats = api("GET", "/knowledge/stats")
        if stats:
            left, middle, right = st.columns(3)
            left.metric("Tài liệu", stats["documents"])
            middle.metric("Đoạn tri thức", stats["chunks"])
            right.metric("Khái niệm", stats["concepts"])
    documents = api("GET", "/documents?production_only=true") or []
    if not documents:
        st.info("Chưa có tài liệu tham khảo. Bạn có thể thêm tài liệu bên dưới.")
    for document in documents:
        label = {"ready": "Sẵn sàng", "inactive": "Đã ẩn", "failed": "Cần cập nhật", "indexing": "Đang xử lý", "pending": "Chờ xử lý"}.get(document["status"], "Đang cập nhật")
        with st.expander(f"{document['title']} · {label}"):
            st.link_button("Nguồn gốc ↗", document["source_url"])
            st.caption(f"{document['publisher']} · {document['language']} · {document['topic']}")
            st.caption("Cập nhật nguồn: " + str(document.get("source_updated_at") or "không có thông tin") + " · Nhập lúc: " + document["retrieved_at"])
            if document["error"]:
                st.error(document["error"])
            if document["embedding_fingerprint"] != config["embedding_fingerprint"]:
                st.warning("Tài liệu cần được cập nhật trước khi có thể tra cứu.")
            left, right = st.columns(2)
            if left.button("Lập chỉ mục lại", key="reindex_"+document["id"]):
                if api("POST", "/documents/"+document["id"]+"/reindex"):
                    st.rerun()
            if right.button("Vô hiệu hóa", key="deactivate_"+document["id"], disabled=document["status"] == "inactive"):
                if api("POST", "/documents/"+document["id"]+"/deactivate"):
                    st.rerun()
    with st.form("import_form"):
        st.markdown("**Tạo knowledge từ file**")
        uploaded = st.file_uploader("TXT, Markdown, PDF văn bản hoặc Word · tối đa 2 MB", type=["md", "txt", "pdf", "docx"])
        title = st.text_input("Tiêu đề")
        publisher = st.text_input("Đơn vị phát hành")
        url = st.text_input("Đường dẫn nguồn http/https")
        language = st.selectbox("Ngôn ngữ", ["vi", "en"])
        topic = st.text_input("Chủ đề", value="overview")
        imported = st.form_submit_button("Tạo knowledge", type="primary")
    if imported:
        if not uploaded or not title.strip() or not publisher.strip() or not url.strip():
            st.error("Cần chọn file và điền đầy đủ metadata nguồn.")
        else:
            with st.spinner("Đang đọc file và tạo knowledge…"):
                result = api("POST", "/knowledge/generate", files={"file": (uploaded.name, uploaded.getvalue(), "application/octet-stream")},
                    data={"metadata": json.dumps({"title": title, "publisher": publisher, "source_url": url, "language": language, "topic": topic})})
            if result:
                st.success("Đã tạo knowledge; " + ("nội dung không đổi." if result.get("unchanged") else "tài liệu đã sẵn sàng cho hỏi đáp."))
                st.rerun()

st.caption("Thông tin hỗ trợ tìm hiểu sức khỏe, không thay thế đánh giá của bác sĩ.")
