import bleach
import markdown


def safe_markdown(value: str) -> str:
    return bleach.clean(markdown.markdown(value, extensions=["tables", "fenced_code"]),
        tags=["p", "strong", "em", "a", "ul", "ol", "li", "code", "pre", "blockquote", "h1", "h2", "h3", "br", "table", "thead", "tbody", "tr", "th", "td"],
        attributes={"a": ["href", "title"]}, protocols=["http", "https"], strip=True)
