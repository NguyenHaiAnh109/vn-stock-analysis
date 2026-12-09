"""
Unit test cho các module crawler (StockPriceCrawler, CompanyProfileCrawler, MarketIndexCrawler).
Toàn bộ test chạy offline (dùng mock data), không gọi API thật.
"""

import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
import yaml

from craw_du_lieu import __main__ as cli
from craw_du_lieu.company_profile_crawler import CompanyProfileCrawler
from craw_du_lieu.config import CrawlerConfig
from craw_du_lieu.exceptions import APIResponseError
from craw_du_lieu.market_index_crawler import MarketIndexCrawler
from craw_du_lieu.stock_price_crawler import StockPriceCrawler


def ghi_cau_hinh_mau(
    thu_muc: Path, danh_sach_ma: list[str], tu_ngay: str, den_ngay: str
) -> Path:
    """Ghi cấu hình để mỗi ca kiểm thử dùng thư mục tạm riêng."""
    thu_muc_raw = thu_muc / "raw"
    thu_muc_cache = thu_muc / "cache"
    cau_hinh = {
        "collection_period": {"start_date": tu_ngay, "end_date": den_ngay},
        "tickers": danh_sach_ma,
        "indices": [],
        "endpoints": {
            "ssi_stock_chart": "stock",
            "ssi_index_chart": "index",
            "vndirect_stocks": "profiles",
            "vndirect_industry": "industry",
        },
        "paths": {
            "raw_dir": str(thu_muc_raw),
            "raw_stock_dir": str(thu_muc_raw / "stock"),
            "raw_profile_dir": str(thu_muc_raw / "profile"),
            "crawl_cache": str(thu_muc_cache),
            "summary_json": str(thu_muc_cache / "summary.json"),
        },
    }
    tep_cau_hinh = thu_muc / "cau_hinh.yaml"
    tep_cau_hinh.write_text(yaml.safe_dump(cau_hinh), encoding="utf-8")
    return tep_cau_hinh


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
    phien_dau = 1704153600  # 2024-01-02 theo UTC
    phien_sau = 1704240000  # 2024-01-03 theo UTC

    with patch.object(crawler, "fetch_raw", return_value=sample_stock_raw_json) as tai_gia:
        mot_phien = crawler.crawl_ticker("FPT", phien_dau, phien_dau, tmp_path)
        hai_phien = crawler.crawl_ticker("FPT", phien_dau, phien_sau, tmp_path)
        assert tai_gia.call_count == 2

        # Hỏi lại khoảng một phiên để kiểm tra crawler đọc từ cache.
        doc_lai_mot_phien = crawler.crawl_ticker("FPT", phien_dau, phien_dau, tmp_path)
        assert tai_gia.call_count == 2

    assert len(mot_phien) == 1
    assert len(hai_phien) == 2
    assert len(doc_lai_mot_phien) == 1
    tep_cache = list(tmp_path.glob("*.json"))
    assert len(tep_cache) == 2


def test_export_snapshot_keeps_existing_destination(tmp_path: Path) -> None:
    """Xuất vào thư mục đã tồn tại phải giữ nguyên nội dung của người dùng."""
    destination = tmp_path / "export"
    destination.mkdir()
    original = destination / "giu_lai.txt"
    original.write_text("du lieu hien co")
    with pytest.raises(FileExistsError):
        cli.export_snapshot({}, destination)
    assert original.read_text() == "du lieu hien co"


def test_crawler_partial_reports_failed_symbol(
    tmp_path: Path, sample_stock_raw_json: dict
) -> None:
    """Ghi đúng mã bị lỗi và chưa xuất dữ liệu khi tải thiếu."""
    tep_cau_hinh = ghi_cau_hinh_mau(
        tmp_path, ["FPT", "ERR"], "2024-01-02", "2024-01-03"
    )
    cau_hinh = CrawlerConfig(tep_cau_hinh)
    thu_muc_xuat = tmp_path / "export"
    tep_bao_cao = tmp_path / "cache" / "summary.json"
    ho_so_mau = ([{"code": "FPT", "floor": "HOSE"}], [{"industryLevel": "1"}])

    def gia_lap_tai_gia(ma, _tu_phien, _den_phien):
        if ma == "ERR":
            raise APIResponseError("Lỗi mô phỏng")
        return sample_stock_raw_json

    with (
        patch.object(StockPriceCrawler, "fetch_raw", side_effect=gia_lap_tai_gia),
        patch.object(CompanyProfileCrawler, "fetch_raw", return_value=ho_so_mau),
    ):
        ma_thoat = cli.collect(thu_muc_xuat, cau_hinh)

    bao_cao = json.loads(tep_bao_cao.read_text(encoding="utf-8"))

    assert ma_thoat == 2
    assert bao_cao["successful_tickers"] == ["FPT"]
    assert "stock:ERR" in bao_cao["errors"]
    assert not thu_muc_xuat.exists()