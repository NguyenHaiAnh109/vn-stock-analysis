#!/usr/bin/env python3
"""Thu thập riêng; giữ nguyên bản dữ liệu thô dùng để tái lập đồ án."""

import argparse
import datetime
import logging
import re
import shutil
import tempfile
from pathlib import Path

from .chart_cache import chart_checkpoint, read_chart, select_dates
from .company_profile_crawler import CompanyProfileCrawler
from .config import CrawlerConfig
from .data_source import DataSource
from .exceptions import APIResponseError, StockAnalysisException
from .market_index_crawler import MarketIndexCrawler
from .stock_price_crawler import StockPriceCrawler

ROOT = Path(__file__).resolve().parents[1]
LOGGER = logging.getLogger(__name__)


def parse_arguments() -> argparse.Namespace:
    """Đọc tùy chọn thu thập và xuất bản sao."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("pilot", "full"), default="full")
    parser.add_argument("--config", default="cau_hinh.yaml")
    parser.add_argument("--force", action="store_true", help="Tải lại vào bộ đệm riêng")
    parser.add_argument("--tickers", nargs="+")
    export = parser.add_mutually_exclusive_group()
    export.add_argument("--export-dir", type=Path)
    export.add_argument("--export-to-root", action="store_true",
                        help="Xuất vào data/crawl_export mới")
    return parser.parse_args()


def export_snapshot(files: dict[Path, Path], destination: Path) -> None:
    """Xuất bản sao hoàn chỉnh vào một thư mục đích mới."""
    if destination.exists():
        raise FileExistsError(f"Thư mục xuất đã tồn tại: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as workspace:
        snapshot = Path(workspace) / "snapshot"
        snapshot.mkdir()
        for relative_path, source in files.items():
            target = snapshot / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        snapshot.rename(destination)


def collect(args: argparse.Namespace, config: CrawlerConfig) -> int:
    """Ghi kết quả từng nguồn và trả mã thoát theo tình trạng thu thập."""
    tickers = args.tickers or (
        ["FPT", "HPG", "ACB", "VNM", "VCB"] if args.mode == "pilot" else config.tickers
    )
    tickers = list(dict.fromkeys(ticker.strip().upper() for ticker in tickers))
    if not tickers or any(not re.fullmatch(r"[A-Z0-9]+", ticker) for ticker in tickers):
        raise ValueError("Danh sách mã cổ phiếu rỗng hoặc có mã không hợp lệ")
    start_date = "2020-01-01" if args.mode == "pilot" and not args.tickers else config.start_date
    start = config.date_to_unix_timestamp(start_date)
    end = config.end_timestamp
    if start > end:
        raise ValueError("Ngày bắt đầu sau ngày kết thúc")

    paths = config.paths
    cache = ROOT / paths["crawl_cache"]
    raw_root = ROOT / paths["raw_dir"]
    summary_path = ROOT / paths["summary_json"]
    destination = args.export_dir or (ROOT / "data/crawl_export" if args.export_to_root else None)
    outputs = [cache, summary_path]
    if destination is not None:
        outputs.append(destination)
    if any(path.resolve().is_relative_to(raw_root.resolve()) for path in outputs):
        raise ValueError("Đường dẫn đầu ra thu thập phải nằm ngoài data/raw")
    snapshot = config.snapshot_period
    use_snapshot = not args.force and snapshot is not None and snapshot[0] <= start <= end <= snapshot[1]
    options = {
        "timeout": config.timeout,
        "retry_count": config.retry_count,
        "delay_seconds": config.delay_seconds,
        "user_agent": config.user_agent,
    }
    stocks = StockPriceCrawler(base_url=config.endpoints["ssi_stock_chart"], **options)
    indices = MarketIndexCrawler(base_url=config.endpoints["ssi_index_chart"], **options)
    profiles = CompanyProfileCrawler(
        stocks_url=config.endpoints["vndirect_stocks"],
        industry_url=config.endpoints["vndirect_industry"],
        **options,
    )
    files: dict[Path, Path] = {}
    errors: dict[str, str] = {}
    counts = {"stock": 0, "index": 0, "profile": 0}

    def collect_chart(kind: str, symbol: str, crawler: DataSource) -> None:
        source = ROOT / paths[f"raw_{kind}_dir"]
        staged = chart_checkpoint(cache / source.name, symbol, start, end)
        legacy = source / f"{symbol}.json"
        try:
            if not args.force and staged.is_file():
                raw = read_chart(staged)
            elif use_snapshot and legacy.is_file():
                raw = read_chart(legacy)
            else:
                raw = crawler.fetch_raw(symbol, start, end)
            frame = select_dates(crawler.to_dataframe(raw, symbol), start, end)
            if frame.empty:
                raise APIResponseError("Không có phiên giao dịch trong khoảng yêu cầu")
            crawler.save_raw_json(raw, staged)
            files[Path(source.name) / legacy.name] = staged
            counts[kind] += len(frame)
        except (OSError, ValueError, TypeError, StockAnalysisException) as exc:
            errors[f"{kind}:{symbol}"] = str(exc)
            LOGGER.error("%s %s: %s", kind, symbol, exc)

    for symbol in tickers:
        collect_chart("stock", symbol, stocks)
    for item in config.indices:
        collect_chart("index", item["code"], indices)

    profile_source = ROOT / paths["raw_profile_dir"]
    profile_names = ("stocks_finfo_raw.json", "industry_classification_raw.json")
    profile_paths = tuple(profile_source / name for name in profile_names)
    profile_cache = cache / profile_source.name / "company_profile.json"
    try:
        if not args.force and profile_cache.is_file():
            profile_raw = tuple(read_chart(profile_cache))
        elif use_snapshot and all(path.is_file() for path in profile_paths):
            profile_raw = tuple(read_chart(path) for path in profile_paths)
        else:
            profile_raw = profiles.fetch_raw(config.exchanges)
        if not all(profile_raw):
            raise APIResponseError("Thiếu hồ sơ hoặc danh mục ICB")
        counts["profile"] = len(profiles.to_dataframe(profile_raw))
        profiles.save_raw_json(profile_raw, profile_cache)
        for name, payload in zip(profile_names, profile_raw, strict=True):
            staged = profile_cache.parent / name
            profiles.save_raw_json(payload, staged)
            files[Path(profile_source.name) / name] = staged
    except (OSError, ValueError, TypeError, StockAnalysisException) as exc:
        errors["profile"] = str(exc)
        LOGGER.error("Hồ sơ doanh nghiệp: %s", exc)

    if destination is not None and files:
        try:
            export_snapshot(files, destination)
        except OSError as exc:
            errors["export"] = str(exc)
            LOGGER.error("Xuất dữ liệu: %s", exc)

    status = ("partial" if any(counts.values()) else "failed") if errors else "success"
    summary = {
        "status": status,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "period": {"start_date": start_date, "end_date": config.end_date},
        "requested_tickers": tickers,
        "successful_tickers": [symbol for symbol in tickers if f"stock:{symbol}" not in errors],
        "records": counts,
        "errors": errors,
    }
    DataSource.save_raw_json(summary, summary_path)
    LOGGER.info("%s: %s", status, counts)
    return {"success": 0, "partial": 2, "failed": 1}[status]


def main() -> int:
    """Điểm vào của công cụ thu thập."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_arguments()
    try:
        return collect(args, CrawlerConfig(ROOT / args.config))
    except (OSError, ValueError, KeyError, StockAnalysisException) as exc:
        LOGGER.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
