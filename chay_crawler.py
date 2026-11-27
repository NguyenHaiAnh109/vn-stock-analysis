#!/usr/bin/env python3
"""
Điểm thực thi chính (Main Entrypoint) của bộ công cụ Crawl dữ liệu độc lập.
Lưu ý: Mọi dữ liệu thu thập chỉ được lưu và thay đổi DUY NHẤT trong thư mục Craw/.

Cách sử dụng:
    # 1. Chạy từ thư mục gốc:
    python Craw/chay_crawler.py --mode pilot
    python Craw/chay_crawler.py --mode full

    # 2. Hoặc cd vào thư mục Craw rồi chạy:
    cd Craw
    python chay_crawler.py --mode pilot
    python chay_crawler.py --mode full
"""

import argparse
import datetime
import json
import logging
import os
import shutil
import sys
from pathlib import Path

# Đảm bảo thư mục Craw được thêm vào sys.path để import gói src
CRAW_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(CRAW_DIR))

from src.config import CrawlerConfig
from src.stock_price_crawler import StockPriceCrawler
from src.company_profile_crawler import CompanyProfileCrawler
from src.market_index_crawler import MarketIndexCrawler

logger = logging.getLogger("Craw")


def setup_logging(log_level: int = logging.INFO) -> None:
    """Cấu hình định dạng logging chuẩn cho console."""
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] [Craw] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_arguments() -> argparse.Namespace:
    """Phân tích các tham số dòng lệnh."""
    parser = argparse.ArgumentParser(
        description="Bộ công cụ độc lập thu thập dữ liệu chứng khoán Việt Nam từ REST API (SSI & VNDIRECT)"
    )
    parser.add_argument(
        "--mode",
        choices=["pilot", "full"],
        default="full",
        help="Chế độ chạy: 'pilot' (5 mã 2020-2025) hoặc 'full' (toàn bộ 111 mã từ 2016-2025)",
    )
    parser.add_argument(
        "--config",
        default=str(CRAW_DIR / "cau_hinh.yaml"),
        help="Đường dẫn đến tệp cấu hình cau_hinh.yaml (mặc định: Craw/cau_hinh.yaml)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Bắt buộc tải lại từ API ngay cả khi đã có tệp JSON thô trong Craw/data/raw/",
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=None,
        help="Danh sách mã cổ phiếu cụ thể cần cào (ví dụ: --tickers FPT HPG VCB)",
    )
    parser.add_argument(
        "--export-to-root",
        action="store_true",
        help="Tùy chọn: Đồng bộ bản sao dữ liệu đã cào ra thư mục data/raw/ ở gốc dự án",
    )
    return parser.parse_args()


def resolve_path(base_dir: Path, rel_path: str | Path) -> Path:
    """Chuyển đổi đường dẫn tương đối thành tuyệt đối dựa trên thư mục Craw."""
    p = Path(rel_path)
    if p.is_absolute():
        return p
    return (base_dir / p).resolve()


def main() -> int:
    """Hàm điều phối chính quá trình crawl dữ liệu độc lập trong folder Craw."""
    setup_logging(logging.INFO)
    args = parse_arguments()

    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = (CRAW_DIR / config_path).resolve()

    if not config_path.exists():
        logger.error("Không tìm thấy tệp cấu hình: %s", config_path)
        return 1

    cfg = CrawlerConfig(config_path)
    logger.info("=== BẮT ĐẦU CÔNG CỤ CRAWL DỮ LIỆU ĐỘC LẬP (ISOLATED IN Craw/) ===")
    logger.info("Cấu hình nạp từ: %s", config_path)
    logger.info("Chế độ chạy: %s | Bắt buộc tải lại: %s", args.mode, args.force)

    # Đảm bảo tất cả đường dẫn lưu trữ đều nằm trong Craw/
    paths = cfg.paths
    raw_stock_dir = resolve_path(CRAW_DIR, paths.get("raw_stock_dir", "data/raw/source_a_stock_price"))
    raw_profile_dir = resolve_path(CRAW_DIR, paths.get("raw_profile_dir", "data/raw/source_b_company_profile"))
    raw_index_dir = resolve_path(CRAW_DIR, paths.get("raw_index_dir", "data/raw/source_c_market_index"))
    summary_path = resolve_path(CRAW_DIR, paths.get("summary_json", "data/crawl_summary.json"))

    raw_stock_dir.mkdir(parents=True, exist_ok=True)
    raw_profile_dir.mkdir(parents=True, exist_ok=True)
    raw_index_dir.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info("Dữ liệu chỉ được lưu trữ và thay đổi duy nhất tại: %s", CRAW_DIR / "data/raw")

    # Xác định danh sách mã cổ phiếu và mốc thời gian
    if args.tickers:
        tickers = [t.upper() for t in args.tickers]
        start_date = cfg.start_date
        end_date = cfg.end_date
    elif args.mode == "pilot":
        tickers = ["FPT", "HPG", "ACB", "VNM", "VCB"]
        start_date = "2020-01-01"
        end_date = "2025-12-31"
    else:
        tickers = cfg.tickers
        start_date = cfg.start_date
        end_date = cfg.end_date

    logger.info("Phạm vi cào: %d mã cổ phiếu từ %s đến %s", len(tickers), start_date, end_date)

    start_ts = CrawlerConfig.date_to_unix_timestamp(start_date)
    end_ts = CrawlerConfig.date_to_unix_timestamp(end_date)

    # 1. Khởi tạo và cào Bảng 1: Lịch sử giá cổ phiếu (SSI iBoard API)
    logger.info("--> [1/3] Thu thập dữ liệu Giá cổ phiếu lịch sử (Source A - SSI)...")
    stock_crawler = StockPriceCrawler(
        base_url=cfg.endpoints.get("ssi_stock_chart", "https://iboard-api.ssi.com.vn/statistics/charts/history"),
        timeout=cfg.timeout,
        retry_count=cfg.retry_count,
        delay_seconds=cfg.delay_seconds,
        user_agent=cfg.user_agent,
    )
    df_stocks = stock_crawler.crawl_batch(
        tickers=tickers,
        start_ts=start_ts,
        end_ts=end_ts,
        raw_dir=raw_stock_dir,
        force_reload=args.force,
    )
    logger.info("Đã cào/nạp thành công: %d dòng giá cổ phiếu", len(df_stocks))

    # 2. Khởi tạo và cào Bảng 2: Hồ sơ doanh nghiệp và ngành ICB (VNDIRECT Finfo API)
    logger.info("--> [2/3] Thu thập dữ liệu Hồ sơ doanh nghiệp & Ngành ICB (Source B - VNDIRECT)...")
    profile_crawler = CompanyProfileCrawler(
        stocks_url=cfg.endpoints.get("vndirect_stocks", "https://api-finfo.vndirect.com.vn/v4/stocks"),
        industry_url=cfg.endpoints.get("vndirect_industry", "https://api-finfo.vndirect.com.vn/v4/industry_classification"),
        timeout=cfg.timeout,
        retry_count=cfg.retry_count,
        delay_seconds=cfg.delay_seconds,
        user_agent=cfg.user_agent,
    )
    df_profiles = profile_crawler.crawl_and_save(
        raw_dir=raw_profile_dir,
        force_reload=args.force,
    )
    logger.info("Đã cào/nạp thành công: %d hồ sơ doanh nghiệp", len(df_profiles))

    # 3. Khởi tạo và cào Bảng 3: Chuỗi chỉ số thị trường VNINDEX & HNXINDEX (SSI iBoard API)
    logger.info("--> [3/3] Thu thập dữ liệu Chỉ số thị trường (Source C - SSI)...")
    index_crawler = MarketIndexCrawler(
        base_url=cfg.endpoints.get("ssi_index_chart", "https://iboard-api.ssi.com.vn/statistics/charts/history"),
        timeout=cfg.timeout,
        retry_count=cfg.retry_count,
        delay_seconds=cfg.delay_seconds,
        user_agent=cfg.user_agent,
    )
    df_indices = index_crawler.crawl_indices(
        indices_config=cfg.indices,
        start_ts=start_ts,
        end_ts=end_ts,
        raw_dir=raw_index_dir,
        force_reload=args.force,
    )
    logger.info("Đã cào/nạp thành công: %d dòng chỉ số thị trường", len(df_indices))

    # Lưu thống kê tổng hợp tóm tắt vào Craw/data/crawl_summary.json
    def get_dir_size_mb(d: Path) -> float:
        total = 0
        if d.exists():
            for p in d.glob("**/*"):
                if p.is_file():
                    total += p.stat().st_size
        return total / (1024 * 1024)

    summary_data = {
        "status": "success",
        "timestamp": datetime.datetime.now().isoformat(),
        "mode": args.mode,
        "tickers_count": len(tickers),
        "period": {"start_date": start_date, "end_date": end_date},
        "records": {
            "stock_price_records": len(df_stocks),
            "company_profile_records": len(df_profiles),
            "market_index_records": len(df_indices),
        },
        "storage_mb": {
            "stock_price_mb": round(get_dir_size_mb(raw_stock_dir), 2),
            "company_profile_mb": round(get_dir_size_mb(raw_profile_dir), 2),
            "market_index_mb": round(get_dir_size_mb(raw_index_dir), 2),
            "total_raw_mb": round(get_dir_size_mb(CRAW_DIR / "data/raw"), 2),
        },
        "storage_location": str(CRAW_DIR / "data/raw"),
    }

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, ensure_ascii=False, indent=2)

    logger.info("Đã ghi tệp tổng kết crawl vào: %s", summary_path)
    logger.info("Tổng dung lượng dữ liệu trong Craw/data/raw: %.2f MB", summary_data["storage_mb"]["total_raw_mb"])

    # Xử lý tùy chọn export ra root nếu người dùng yêu cầu
    if args.export_to_root:
        root_data_raw = (CRAW_DIR.parent / "data/raw").resolve()
        logger.info("Đồng bộ dữ liệu sang thư mục gốc dự án: %s", root_data_raw)
        root_data_raw.mkdir(parents=True, exist_ok=True)
        for item in (CRAW_DIR / "data/raw").iterdir():
            target = root_data_raw / item.name
            if item.is_dir():
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(item, target)
            else:
                shutil.copy2(item, target)
        logger.info("Đã đồng bộ xong dữ liệu ra gốc!")

    logger.info("=== HOÀN TẤT THU THẬP DỮ LIỆU ĐỘC LẬP TRONG THƯ MỤC Craw/ ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
