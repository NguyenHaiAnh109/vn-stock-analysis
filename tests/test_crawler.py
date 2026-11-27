"""
Unit test cho các module crawler (StockPriceCrawler, CompanyProfileCrawler, MarketIndexCrawler).
Toàn bộ test chạy offline (dùng mock data), tuyệt đối không gọi API thật.
"""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pandas as pd
import pytest

from src.exceptions import APIResponseError
from src.stock_price_crawler import StockPriceCrawler
from src.company_profile_crawler import CompanyProfileCrawler
from src.market_index_crawler import MarketIndexCrawler


@pytest.fixture
def sample_stock_raw_json() -> dict:
    """Fixture trả về dữ liệu JSON mẫu của một mã cổ phiếu."""
    return {
        "code": "SUCCESS",
        "message": "Get chart history data success",
        "data": {
            "t": [1704153600, 1704240000],
            "o": [100.5, 102.0],
            "h": [103.0, 104.5],
            "l": [100.0, 101.5],
            "c": [102.5, 103.0],
            "v": [1500000, 2100000],
            "s": "ok"
        }
    }


@pytest.fixture
def sample_empty_raw_json() -> dict:
    """Fixture trả về JSON rỗng không có phiên giao dịch."""
    return {
        "code": "SUCCESS",
        "message": "No data",
        "data": {
            "t": [],
            "o": [],
            "h": [],
            "l": [],
            "c": [],
            "v": [],
            "s": "no_data"
        }
    }


def test_stock_crawler_to_dataframe(sample_stock_raw_json: dict) -> None:
    """Kiểm tra chuyển đổi từ JSON hợp lệ sang DataFrame chuẩn."""
    crawler = StockPriceCrawler()
    df = crawler.to_dataframe(sample_stock_raw_json, "FPT")

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 2
    assert list(df.columns) == [
        "ticker", "date", "open", "high", "low", "close",
        "adjusted_close", "volume", "source", "retrieved_at"
    ]
    assert df["ticker"].iloc[0] == "FPT"
    assert df["close"].iloc[0] == 102.5
    assert df["volume"].iloc[1] == 2100000
    assert pd.api.types.is_datetime64_any_dtype(df["date"])


def test_stock_crawler_empty_data(sample_empty_raw_json: dict) -> None:
    """Kiểm tra xử lý phản hồi rỗng từ API: không crash và trả về DataFrame rỗng có cột."""
    crawler = StockPriceCrawler()
    df = crawler.to_dataframe(sample_empty_raw_json, "XYZ")

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 0
    assert "ticker" in df.columns
    assert "close" in df.columns


def test_stock_crawler_malformed_response() -> None:
    """Kiểm tra phản hồi sai cấu trúc hoặc lỗi máy chủ sinh ngoại lệ APIResponseError."""
    crawler = StockPriceCrawler()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"code": "ERROR_INTERNAL", "message": "Backend failure"}

    with patch.object(crawler, "request_with_retry", return_value=mock_resp):
        with pytest.raises(APIResponseError):
            crawler.fetch_raw("FPT", 1704153600, 1704240000)


def test_raw_data_preservation(tmp_path: Path, sample_stock_raw_json: dict) -> None:
    """Kiểm tra tính bất biến của tệp raw JSON: ghi tệp và đọc lại không bị biến đổi."""
    crawler = StockPriceCrawler()
    raw_file = tmp_path / "raw_FPT.json"

    # Lưu raw JSON
    crawler.save_raw_json(sample_stock_raw_json, raw_file)
    assert raw_file.exists()

    with open(raw_file, "r", encoding="utf-8") as f:
        loaded = json.load(f)

    # Đảm bảo dữ liệu nguyên vẹn từng trường
    assert loaded == sample_stock_raw_json
    assert loaded["data"]["t"] == [1704153600, 1704240000]


def test_stock_crawler_cache_and_special_methods(sample_stock_raw_json: dict) -> None:
    """Kiểm tra các phương thức đặc biệt __getitem__, __contains__, __repr__."""
    crawler = StockPriceCrawler()
    df = crawler.to_dataframe(sample_stock_raw_json, "HPG")
    crawler._cached_dfs["HPG"] = df

    assert "HPG" in crawler
    assert "ACB" not in crawler
    assert len(crawler["HPG"]) == 2
    assert "StockPriceCrawler" in repr(crawler)


def test_company_profile_crawler_to_dataframe() -> None:
    """Kiểm tra chuyển đổi hồ sơ doanh nghiệp và ghép nối ICB ngành."""
    crawler = CompanyProfileCrawler()
    stocks = [
        {"code": "FPT", "floor": "HOSE", "companyName": "CTCP FPT", "listedDate": "2006-12-13"},
        {"code": "HPG", "floor": "HOSE", "companyName": "CTCP Tập đoàn Hòa Phát", "listedDate": "2007-11-15"}
    ]
    icb = [
        {"industryLevel": "1", "englishName": "TECHNOLOGY", "vietnameseName": "Công nghệ", "codeList": "FPT"},
        {"industryLevel": "2", "englishName": "Technology", "vietnameseName": "Công nghệ", "codeList": "FPT"},
        {"industryLevel": "1", "englishName": "BASIC MATERIALS", "vietnameseName": "Vật liệu cơ bản", "codeList": "HPG"},
    ]

    df = crawler.to_dataframe((stocks, icb))
    assert len(df) == 2
    assert "sector" in df.columns
    assert "industry" in df.columns

    fpt_row = df[df["ticker"] == "FPT"].iloc[0]
    assert "Công nghệ" in fpt_row["sector"]
    assert fpt_row["exchange"] == "HOSE"


def test_market_index_crawler_to_dataframe() -> None:
    """Kiểm tra chuyển đổi chỉ số thị trường VN-Index."""
    crawler = MarketIndexCrawler()
    raw = {
        "code": "SUCCESS",
        "data": {
            "t": [1704153600],
            "o": [1130.0],
            "h": [1135.5],
            "l": [1128.2],
            "c": [1131.7],
            "v": [650000000]
        }
    }
    df = crawler.to_dataframe(raw, "VNINDEX")
    assert len(df) == 1
    assert df["index_code"].iloc[0] == "VNINDEX"
    assert df["close"].iloc[0] == 1131.7
