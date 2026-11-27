"""
Module thu thập thông tin doanh nghiệp và phân loại ngành ICB (Source B - Company Profile Data).
Kế thừa từ DataSource, kết nối tới VNDIRECT Finfo API, xử lý phân trang và
ánh xạ hệ thống phân ngành quốc tế ICB (Industry Classification Benchmark).
"""

from typing import Any
import datetime
import logging
from pathlib import Path
import pandas as pd

from .data_source import DataSource

logger = logging.getLogger(__name__)


class CompanyProfileCrawler(DataSource):
    """
    Crawler thu thập thông tin doanh nghiệp niêm yết trên HOSE và HNX,
    đồng thời phân loại ngành theo chuẩn ICB Level 1 (Sector) và Level 2 (Industry).
    """

    def __init__(
        self,
        stocks_url: str = "https://api-finfo.vndirect.com.vn/v4/stocks",
        industry_url: str = "https://api-finfo.vndirect.com.vn/v4/industry_classification",
        timeout: int = 30,
        retry_count: int = 3,
        delay_seconds: float = 0.8,
        user_agent: str | None = None,
    ) -> None:
        super().__init__(
            name="VNDIRECT Finfo API - Company Profile",
            base_url=stocks_url,
            timeout=timeout,
            retry_count=retry_count,
            delay_seconds=delay_seconds,
            user_agent=user_agent,
        )
        self._industry_url = industry_url
        self._cached_profile_df: pd.DataFrame | None = None

    def fetch_raw(
        self,
        floors: list[str] | None = None,
        page_size: int = 1000,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """
        Thu thập dữ liệu thô: danh sách mã cổ phiếu và danh mục phân ngành ICB.
        Hỗ trợ phân trang theo chuẩn VNDIRECT Finfo API.

        Args:
            floors: Danh sách sàn ('HOSE', 'HNX').
            page_size: Số phần tử trên mỗi trang.

        Returns:
            tuple: (danh_sách_cổ_phiếu, danh_sách_phân_ngành_icb)
        """
        floor_str = ",".join(floors or ["HOSE", "HNX"])
        all_stocks: list[dict[str, Any]] = []
        current_page = 1
        total_pages = 1

        logger.info("Đang tải danh sách cổ phiếu từ VNDIRECT Finfo (sàn: %s)...", floor_str)

        while current_page <= total_pages:
            params = {
                "q": f"type:STOCK~floor:{floor_str}",
                "size": page_size,
                "page": current_page,
            }
            resp = self.request_with_retry(self._base_url, params=params)
            payload = resp.json()
            items = payload.get("data") or []
            all_stocks.extend(items)

            total_pages = payload.get("totalPages", 1)
            logger.info("Đã tải trang %d/%d (lấy được %d mã)", current_page, total_pages, len(all_stocks))
            current_page += 1

        logger.info("Đang tải danh mục phân ngành ICB từ VNDIRECT...")
        icb_params = {"size": 250, "page": 1}
        resp_icb = self.request_with_retry(self._industry_url, params=icb_params)
        icb_items = resp_icb.json().get("data") or []
        logger.info("Đã tải %d danh mục phân loại ngành ICB.", len(icb_items))

        return all_stocks, icb_items

    def to_dataframe(
        self,
        raw_data: tuple[list[dict[str, Any]], list[dict[str, Any]]],
        retrieved_at: str | None = None,
    ) -> pd.DataFrame:
        """
        Chuyển đổi dữ liệu JSON thô thành bảng DataFrame hồ sơ doanh nghiệp chuẩn hóa.

        Args:
            raw_data: Cặp (all_stocks, icb_items).
            retrieved_at: Thời điểm thu thập.

        Returns:
            pd.DataFrame: Bảng Company Profile hoàn chỉnh.
        """
        stocks, icb_categories = raw_data
        retrieval_time = retrieved_at or datetime.datetime.now(datetime.timezone.utc).isoformat()

        # Xây dựng bảng tra cứu ICB Level 1 (Sector) và Level 2 (Industry / Supersector)
        ticker_to_sector: dict[str, str] = {}
        ticker_to_industry: dict[str, str] = {}

        for cat in icb_categories:
            lvl = str(cat.get("industryLevel", "")).strip()
            v_name = cat.get("vietnameseName", "").strip()
            e_name = cat.get("englishName", "").strip()
            label = f"{e_name} ({v_name})" if v_name else e_name

            code_list = [c.strip().upper() for c in cat.get("codeList", "").split(",") if c.strip()]
            for ticker in code_list:
                if lvl == "1":
                    ticker_to_sector[ticker] = label
                elif lvl == "2":
                    ticker_to_industry[ticker] = label

        rows: list[dict[str, Any]] = []
        for s in stocks:
            sym = str(s.get("code", "")).strip().upper()
            if not sym:
                continue

            floor = str(s.get("floor", "")).strip().upper()
            company_name = str(s.get("companyName", "")).strip()
            listed_date = s.get("listedDate")
            delisted_date = s.get("delistedDate")

            sector = ticker_to_sector.get(sym, "Chưa phân loại (Unclassified)")
            industry = ticker_to_industry.get(sym, "Chưa phân loại (Unclassified)")

            rows.append({
                "ticker": sym,
                "company_name": company_name,
                "exchange": floor,
                "sector": sector,
                "industry": industry,
                "listing_date": pd.to_datetime(listed_date) if listed_date else pd.NaT,
                "delisting_date": pd.to_datetime(delisted_date) if delisted_date else pd.NaT,
                "source": self.name,
                "retrieved_at": retrieval_time,
            })

        df = pd.DataFrame(rows)
        # Loại bỏ trùng mã cổ phiếu nếu có trong phản hồi phân trang
        df = df.drop_duplicates(subset=["ticker"], keep="first").reset_index(drop=True)
        self._cached_profile_df = df
        self._records_count = len(df)
        return df

    def crawl_and_save(
        self,
        raw_dir: Path | str = "data/raw/source_b_company_profile",
        force_reload: bool = False,
    ) -> pd.DataFrame:
        """
        Thu thập và lưu trữ toàn bộ dữ liệu thô của Source B, trả về DataFrame.

        Args:
            raw_dir: Thư mục lưu tệp raw.
            force_reload: Có tải lại từ API hay không.

        Returns:
            pd.DataFrame: Bảng hồ sơ doanh nghiệp.
        """
        p_stocks = Path(raw_dir) / "stocks_finfo_raw.json"
        p_icb = Path(raw_dir) / "industry_classification_raw.json"

        if p_stocks.exists() and p_icb.exists() and not force_reload:
            logger.info("Đọc lại hồ sơ doanh nghiệp từ checkpoint JSON thô: %s, %s", p_stocks, p_icb)
            import json
            with open(p_stocks, "r", encoding="utf-8") as f:
                stocks = json.load(f)
            with open(p_icb, "r", encoding="utf-8") as f:
                icb = json.load(f)
            raw_data = (stocks, icb)
        else:
            raw_data = self.fetch_raw()
            self.save_raw_json(raw_data[0], p_stocks)
            self.save_raw_json(raw_data[1], p_icb)

        df = self.to_dataframe(raw_data)
        logger.info("Đã tạo bảng Company Profile gồm %d doanh nghiệp.", len(df))
        return df
