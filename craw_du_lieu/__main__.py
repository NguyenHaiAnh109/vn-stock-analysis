#!/usr/bin/env python3
"""Thu thập bộ dữ liệu theo cấu hình và xuất sang thư mục mới."""

import argparse
import datetime
import logging
import re
import shutil
import tempfile
from pathlib import Path

from .chart_cache import chart_checkpoint, read_chart, slice_chart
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
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--mode", choices=("raw",), help="Tạo bộ data/raw/ lần đầu")
    output.add_argument(
        "--export-dir", type=Path,
        help="Thư mục mới để lưu bộ dữ liệu đã thu thập",
    )
    return parser.parse_args()


def export_snapshot(files: dict[Path, Path], destination: Path) -> None:
    """Xuất bản sao hoàn chỉnh vào một thư mục đích mới."""
    if destination.exists() or destination.is_symlink():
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


class _CrawlRun:
    """Theo dõi nguồn đọc, tệp có thể xuất và lỗi của một lần thu thập."""

    def __init__(self, destination: Path | None, config: CrawlerConfig) -> None:
        self.config = config
        self.paths = config.paths
        self.cache = ROOT / self.paths["crawl_cache"]
        self.summary_path = ROOT / self.paths["summary_json"]
        raw_dir = ROOT / self.paths["raw_dir"]
        self.destination = raw_dir if destination is None else ROOT / destination
        raw_root = raw_dir.resolve()
        outputs = [self.cache, self.summary_path]
        if destination is not None:
            outputs.append(self.destination)
        if any(path.resolve().is_relative_to(raw_root) for path in outputs):
            raise ValueError("Đường dẫn đầu ra thu thập phải nằm ngoài data/raw")
        if self.destination.exists() or self.destination.is_symlink():
            raise FileExistsError(f"Thư mục xuất đã tồn tại: {self.destination}")

        self.tickers = list(dict.fromkeys(config.tickers))
        if not self.tickers or any(
            not re.fullmatch(r"[A-Z0-9]+", ticker) for ticker in self.tickers
        ):
            raise ValueError("Danh sách mã cổ phiếu rỗng hoặc có mã không hợp lệ")
        self.start = config.start_timestamp
        self.end = config.end_timestamp
        if self.start > self.end:
            raise ValueError("Ngày bắt đầu sau ngày kết thúc")

        self.files: dict[Path, Path] = {}
        self.errors: dict[str, str] = {}
        self.counts = {"stock": 0, "index": 0, "profile": 0}

    def _record_error(self, name: str, error: Exception) -> None:
        self.errors[name] = str(error)
        LOGGER.error("%s: %s", name, error)

    def _collect_chart(self, kind: str, symbol: str, crawler: DataSource) -> None:
        raw_dir = ROOT / self.paths[f"raw_{kind}_dir"]
        key = f"{kind}:{symbol}"
        try:
            checkpoint = chart_checkpoint(self.cache / raw_dir.name, symbol, self.start, self.end)
            if checkpoint.is_file():
                payload, origin = read_chart(checkpoint), "cache"
            else:
                payload, origin = crawler.fetch_raw(symbol, self.start, self.end), "API"

            scoped = slice_chart(payload, self.start, self.end)
            if not scoped["data"]["t"]:
                raise APIResponseError("Không có phiên giao dịch trong khoảng yêu cầu")
            frame = crawler.to_dataframe(scoped, symbol)
            # Checkpoint cũ có thể chứa các phiên nằm ngoài khoảng trong tên tệp.
            if origin != "cache" or scoped is not payload:
                crawler.save_raw_json(scoped, checkpoint)
            self.files[Path(raw_dir.name) / f"{symbol}.json"] = checkpoint
            self.counts[kind] += len(frame)
            LOGGER.info("%s từ %s: %d phiên", key, origin, len(frame))
        except (OSError, ValueError, TypeError, StockAnalysisException) as error:
            self._record_error(key, error)

    def _collect_profiles(self, crawler: CompanyProfileCrawler) -> None:
        raw_dir = ROOT / self.paths["raw_profile_dir"]
        filenames = ("stocks_finfo_raw.json", "industry_classification_raw.json")
        checkpoint = self.cache / raw_dir.name / "company_profile.json"
        try:
            if checkpoint.is_file():
                payload, origin = read_chart(checkpoint), "cache"
            else:
                payload, origin = crawler.fetch_raw(self.config.exchanges), "API"

            if not isinstance(payload, (list, tuple)) or len(payload) != len(filenames):
                raise APIResponseError("Cần hai danh sách: hồ sơ và danh mục ICB")
            if any(
                not isinstance(rows, list) or not rows
                or not all(isinstance(row, dict) for row in rows)
                for rows in payload
            ):
                raise APIResponseError("Thiếu hồ sơ hoặc danh mục ICB hợp lệ")

            frame = crawler.to_dataframe(tuple(payload))
            crawler.save_raw_json(payload, checkpoint)
            for filename, rows in zip(filenames, payload, strict=True):
                staged = checkpoint.parent / filename
                crawler.save_raw_json(rows, staged)
                self.files[Path(raw_dir.name) / filename] = staged
            self.counts["profile"] = len(frame)
            LOGGER.info("profile từ %s: %d hồ sơ", origin, len(frame))
        except (OSError, ValueError, TypeError, StockAnalysisException) as error:
            self._record_error("profile", error)

    def _write_summary(self) -> int:
        status = ("partial" if any(self.counts.values()) else "failed") if self.errors else "success"
        summary = {
            "status": status,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "period": {"start_date": self.config.start_date, "end_date": self.config.end_date},
            "requested_tickers": self.tickers,
            "successful_tickers": [
                symbol for symbol in self.tickers if f"stock:{symbol}" not in self.errors
            ],
            "records": self.counts,
            "errors": self.errors,
        }
        DataSource.save_raw_json(summary, self.summary_path)
        LOGGER.info("%s: %s", status, self.counts)
        return {"success": 0, "partial": 2, "failed": 1}[status]

    def run(self) -> int:
        """Thu thập từng nguồn, xuất bản đầy đủ và ghi báo cáo."""
        config = self.config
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

        for symbol in self.tickers:
            self._collect_chart("stock", symbol, stocks)
        for item in config.indices:
            self._collect_chart("index", item["code"], indices)
        self._collect_profiles(profiles)

        if self.errors:
            LOGGER.warning("Còn lỗi thu thập. Chạy lại cùng lệnh để tiếp tục từ cache.")
        else:
            try:
                export_snapshot(self.files, self.destination)
            except OSError as error:
                self._record_error("export", error)

        return self._write_summary()


def collect(destination: Path | None, config: CrawlerConfig) -> int:
    """Thu thập dữ liệu và tạo thư mục đích mới. None là chế độ tạo data/raw."""
    return _CrawlRun(destination, config).run()


def main() -> int:
    """Điểm vào của công cụ thu thập."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_arguments()
    try:
        # Khi chọn --mode raw, không có đường dẫn xuất riêng.
        return collect(args.export_dir, CrawlerConfig(ROOT / "cau_hinh.yaml"))
    except (OSError, ValueError, KeyError, StockAnalysisException) as exc:
        LOGGER.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
