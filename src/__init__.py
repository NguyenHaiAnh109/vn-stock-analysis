"""
Package Craw - Module chuyên biệt thu thập dữ liệu chứng khoán từ REST API.
Bao gồm:
- StockPriceCrawler: Thu thập lịch sử giá nến ngày từ SSI iBoard API.
- CompanyProfileCrawler: Thu thập danh sách doanh nghiệp và ngành ICB từ VNDIRECT Finfo API.
- MarketIndexCrawler: Thu thập chuỗi chỉ số thị trường VN-Index và HNX-Index từ SSI iBoard API.
- CrawlerConfig: Đối tượng cấu hình nạp từ cau_hinh.yaml.
"""

from .config import CrawlerConfig
from .data_source import DataSource
from .stock_price_crawler import StockPriceCrawler
from .company_profile_crawler import CompanyProfileCrawler
from .market_index_crawler import MarketIndexCrawler
from .exceptions import (
    StockAnalysisException,
    RateLimitError,
    APIResponseError,
    DataValidationError,
    MergeError,
)

__all__ = [
    "CrawlerConfig",
    "DataSource",
    "StockPriceCrawler",
    "CompanyProfileCrawler",
    "MarketIndexCrawler",
    "StockAnalysisException",
    "RateLimitError",
    "APIResponseError",
    "DataValidationError",
    "MergeError",
]
