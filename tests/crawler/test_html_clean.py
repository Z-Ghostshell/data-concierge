from data_concierge_app.crawler.html_clean import extract_links, html_to_clean_text

SAMPLE_HTML = """
<html><head><title>T</title></head>
<body>
<script>ignore()</script>
<nav><a href="/about">About</a></nav>
<main><p>Hello product world</p>
<a href="/products/1">Item</a>
<a href="https://other.com/x">External</a>
<a href="file.pdf">PDF</a>
</main>
</body></html>
"""


def test_html_to_clean_text_strips_scripts():
    text = html_to_clean_text(SAMPLE_HTML)
    assert "ignore" not in text
    assert "Hello product" in text


def test_extract_links_same_domain():
    links = extract_links(SAMPLE_HTML, "https://example.com/page", same_domain_only=True)
    assert "https://example.com/about" in links
    assert "https://example.com/products/1" in links
    assert not any("other.com" in u for u in links)
    assert not any(u.endswith(".pdf") for u in links)
