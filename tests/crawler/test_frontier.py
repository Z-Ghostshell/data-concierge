from data_concierge_app.crawler.frontier import CrawlFrontier


def test_frontier_dedup_and_depth():
    f = CrawlFrontier(max_depth=2, max_pages=10)
    f.seed(["https://example.com/a", "https://example.com/a"])
    assert len(f._queue) == 1
    assert f.enqueue("https://example.com/b", depth=1)
    assert not f.enqueue("https://example.com/b", depth=1)
    assert not f.enqueue("https://example.com/c", depth=3)


def test_frontier_max_pages():
    f = CrawlFrontier(max_depth=5, max_pages=2)
    f.seed(["https://example.com/1", "https://example.com/2", "https://example.com/3"])
    assert len(f._queue) == 2
