from frontend.rendering import safe_markdown


def test_markdown_blocks_html_script_and_dangerous_urls():
    value = safe_markdown('<img src=x onerror="alert(1)"><script>alert(1)</script>[bad](javascript:alert(1)) [source](https://example.org)')
    assert "<script" not in value and "<img" not in value and "javascript:" not in value
    assert 'href="https://example.org"' in value
