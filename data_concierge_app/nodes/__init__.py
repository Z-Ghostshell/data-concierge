"""Auto-register built-in node types shipped in the public tree."""

from data_concierge_app.nodes.analyzer.json_feature import JsonFeatureAnalyzerNode  # noqa: F401
from data_concierge_app.nodes.civic.ics_feed_batch import CivicIcsFeedBatchNode  # noqa: F401
from data_concierge_app.nodes.crawler.guided_extract import GuidedExtractNode  # noqa: F401
from data_concierge_app.nodes.crawler.parallel_extract import ParallelExtractNode  # noqa: F401
from data_concierge_app.nodes.file.csv_ingest import CsvIngestNode  # noqa: F401
from data_concierge_app.nodes.file.xlsx_ingest import XlsxIngestNode  # noqa: F401
from data_concierge_app.nodes.marketing.lead_gen_analyze import MarketingLeadGenAnalyzeNode  # noqa: F401
from data_concierge_app.nodes.marketing.markdown_report import MarketingMarkdownReportNode  # noqa: F401
from data_concierge_app.nodes.marketing.rss_analyze import MarketingRssAnalyzeNode  # noqa: F401
from data_concierge_app.nodes.openmeteo.forecast import OpenMeteoForecastNode  # noqa: F401
from data_concierge_app.nodes.opensky.arrivals import OpenSkyArrivalsNode  # noqa: F401
from data_concierge_app.nodes.rss.feed_collect import RssFeedCollectNode  # noqa: F401
from data_concierge_app.nodes.sink.crawl_bundle import CrawlBundleSinkNode  # noqa: F401
from data_concierge_app.nodes.sink.feature_stack import FeatureStackSinkNode  # noqa: F401
from data_concierge_app.nodes.sink.gcs_write import GcsWriteNode  # noqa: F401
from data_concierge_app.nodes.sink.marketing_yaml import MarketingYamlSinkNode  # noqa: F401
from data_concierge_app.nodes.sink.postgres_upsert import PostgresUpsertNode  # noqa: F401
from data_concierge_app.nodes.sink.signal_upsert import SignalUpsertNode  # noqa: F401
from data_concierge_app.nodes.source.signal_sample import SignalSampleNode  # noqa: F401
from data_concierge_app.nodes.transform.air_arrival_normalize import AirArrivalNormalizeNode  # noqa: F401
from data_concierge_app.nodes.transform.civic_event_normalize import CivicEventNormalizeNode  # noqa: F401
from data_concierge_app.nodes.transform.weather_forecast_normalize import (  # noqa: F401
    WeatherForecastNormalizeNode,
)
