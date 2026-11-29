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
from .exceptions import APIResponseError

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
        stocks = self._fetch_pages(
            self._base_url, {"q": f"type:STOCK~floor:{floor_str}", "size": page_size}
        )
        industry = self._fetch_pages(self._industry_url, {"size": 250})
        return stocks, industry

    def _fetch_pages(self, url: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        page = 1
        total_pages = 1
        records: list[dict[str, Any]] = []
        while page <= total_pages:
            payload = self.request_with_retry(url, params={**params, "page": page}).json()
            items = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(items, list) or not items or not all(
                isinstance(item, dict) for item in items
            ):
                raise APIResponseError(f"Trang {page} trả về dữ liệu thiếu tại {url}")
            total_pages = payload.get("totalPages", 1)
            if type(total_pages) is not int or total_pages < page:
                raise APIResponseError(f"Số trang không hợp lệ tại {url}")
            records.extend(items)
            page += 1
        return records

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
            v_name = (cat.get("vietnameseName") or "").strip()
            e_name = (cat.get("englishName") or "").strip()
            label = f"{e_name} ({v_name})" if v_name else e_name

            code_list = [c.strip().upper() for c in (cat.get("codeList") or "").split(",") if c.strip()]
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

        if not rows:
            raise APIResponseError("Danh sách hồ sơ không có mã hợp lệ")
        df = pd.DataFrame(rows)
        # Loại bỏ trùng mã cổ phiếu nếu có trong phản hồi phân trang
        df = df.drop_duplicates(subset=["ticker"], keep="first").reset_index(drop=True)
        self._cached_profile_df = df
        self._records_count = len(df)
        return df

    def crawl_and_save(
        self,
        raw_dir: Path | str = "data/crawl_cache/source_b_company_profile",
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
        import json

        checkpoint = Path(raw_dir) / "company_profile.json"
        if checkpoint.is_file() and not force_reload:
            with checkpoint.open(encoding="utf-8") as stream:
                stocks, industry = json.load(stream)
            return self.to_dataframe((stocks, industry))

        raw_data = self.fetch_raw()
        df = self.to_dataframe(raw_data)
        self.save_raw_json(raw_data, checkpoint)
        return df
