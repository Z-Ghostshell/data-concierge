from data_concierge_app.crawler.models import PageTypeSpec, SiteProfile


def test_site_profile_classify_url():
    profile = SiteProfile(
        domain="example.com",
        page_types=[PageTypeSpec(name="detail", url_patterns=["/products/"])],
        target_page_types=["detail"],
    )
    assert profile.classify_url("https://example.com/products/1") == "detail"
    assert profile.is_target_page_type("detail")
