"""
Unit test cho các module crawler (StockPriceCrawler, CompanyProfileCrawler, MarketIndexCrawler).
Toàn bộ test chạy offline (dùng mock data), tuyệt đối không gọi API thật.
"""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pandas as pd
import pytest

from thu_thap.exceptions import APIResponseError
from thu_thap.stock_price_crawler import StockPriceCrawler
from thu_thap.company_profile_crawler import CompanyProfileCrawler
from thu_thap.market_index_crawler import MarketIndexCrawler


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


def test_stock_checkpoint_isolated_by_period(
    tmp_path: Path, sample_stock_raw_json: dict
) -> None:
    """Hai khoảng ngày của cùng mã không ghi đè lẫn nhau."""
    crawler = StockPriceCrawler()
    with patch.object(crawler, "fetch_raw", return_value=sample_stock_raw_json) as fetch:
        first = crawler.crawl_ticker("FPT", 1704153600, 1704153600, tmp_path)
        second = crawler.crawl_ticker("FPT", 1704153600, 1704240000, tmp_path)
        cached = crawler.crawl_ticker("FPT", 1704153600, 1704153600, tmp_path)
    assert len(first) == len(cached) == 1
    assert len(second) == fetch.call_count == len(list(tmp_path.glob("*.json"))) == 2


def test_export_snapshot_keeps_existing_destination(tmp_path: Path) -> None:
    """Xuất vào thư mục đã tồn tại phải giữ nguyên nội dung của người dùng."""
    from thu_thap.__main__ import export_snapshot

    destination = tmp_path / "export"
    destination.mkdir()
    original = destination / "giu_lai.txt"
    original.write_text("du lieu hien co")
    with pytest.raises(FileExistsError):
        export_snapshot({}, destination)
    assert original.read_text() == "du lieu hien co"


def test_crawler_partial_reports_failed_symbol(
    tmp_path: Path, sample_stock_raw_json: dict
) -> None:
    """Một mã lỗi phải hiện trong báo cáo và trả mã thoát khác 0."""
    from argparse import Namespace

    import yaml

    from thu_thap.__main__ import collect
    from thu_thap.config import CrawlerConfig

    cfg = tmp_path / "cau_hinh.yaml"
    cfg.write_text(yaml.safe_dump({
        "collection_period": {"start_date": "2024-01-02", "end_date": "2024-01-03"},
        "indices": [],
        "endpoints": {
            "ssi_stock_chart": "stock", "ssi_index_chart": "index",
            "vndirect_stocks": "profiles", "vndirect_industry": "industry",
        },
        "paths": {
            "raw_dir": str(tmp_path / "raw"),
            "raw_stock_dir": str(tmp_path / "raw" / "stock"),
            "raw_profile_dir": str(tmp_path / "raw" / "profile"),
            "crawl_cache": str(tmp_path / "cache"),
            "summary_json": str(tmp_path / "cache" / "summary.json"),
        },
    }), encoding="utf-8")
    args = Namespace(
        mode="full", tickers=["FPT", "ERR"], force=True,
        export_dir=None, export_to_root=False,
    )
    profile = ([{"code": "FPT", "floor": "HOSE"}], [{"industryLevel": "1"}])
    with (
        patch.object(
            StockPriceCrawler, "fetch_raw",
            side_effect=[sample_stock_raw_json, APIResponseError("Lỗi mô phỏng")],
        ),
        patch.object(CompanyProfileCrawler, "fetch_raw", return_value=profile),
    ):
        status = collect(args, CrawlerConfig(cfg))
    summary = json.loads((tmp_path / "cache" / "summary.json").read_text(encoding="utf-8"))
    assert status == 2
    assert summary["status"] == "partial"
    assert summary["successful_tickers"] == ["FPT"]
    assert summary["errors"] == {"stock:ERR": "Lỗi mô phỏng"}
    assert not (tmp_path / "raw").exists()
