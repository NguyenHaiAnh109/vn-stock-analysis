"""
Module thu thập dữ liệu chỉ số thị trường (Source C - Market Index Data).
Kế thừa từ DataSource, thu thập chuỗi dữ liệu nến OHLCV hàng ngày của VN-Index và HNX-Index.
"""

from typing import Any
import datetime
import logging
from pathlib import Path
import pandas as pd

from .data_source import DataSource
from .exceptions import APIResponseError

logger = logging.getLogger(__name__)


class MarketIndexCrawler(DataSource):
    """
    Crawler thu thập dữ liệu chuỗi thời gian của các chỉ số thị trường VN-Index và HNX-Index.
    """

    def __init__(
        self,
        base_url: str = "https://iboard-api.ssi.com.vn/statistics/charts/history",
        timeout: int = 30,
        retry_count: int = 3,
        delay_seconds: float = 0.6,
        user_agent: str | None = None,
    ) -> None:
        super().__init__(
            name="SSI iBoard API - Market Index",
            base_url=base_url,
            timeout=timeout,
            retry_count=retry_count,
            delay_seconds=delay_seconds,
            user_agent=user_agent,
        )

    def fetch_raw(
        self,
        index_symbol: str,
        start_ts: int,
        end_ts: int,
        resolution: str = "D",
    ) -> dict[str, Any]:
        """
        Gọi API SSI lấy dữ liệu nến cho chỉ số thị trường.

        Args:
            index_symbol: Ký hiệu chỉ số tại SSI ('VNINDEX' hoặc 'HNXINDEX').
            start_ts: Unix timestamp bắt đầu.
            end_ts: Unix timestamp kết thúc.
            resolution: Khung thời gian ('D').

        Returns:
            dict: JSON phản hồi từ API.
        """
        params = {
            "symbol": index_symbol.strip().upper(),
            "resolution": resolution,
            "from": start_ts,
            "to": end_ts,
        }
        resp = self.request_with_retry(self._base_url, params=params)
        payload = resp.json()
        if payload.get("code") != "SUCCESS" and "data" not in payload:
            raise APIResponseError(
                f"Lỗi khi lấy chỉ số {index_symbol} từ SSI",
                {"payload": payload}
            )
        return payload

    def to_dataframe(
        self,
        raw_data: dict[str, Any],
        standard_index_code: str,
        retrieved_at: str | None = None,
    ) -> pd.DataFrame:
        """
        Chuyển đổi dữ liệu JSON thô của chỉ số thành DataFrame chuẩn.

        Args:
            raw_data: JSON thô từ API.
            standard_index_code: Mã chuẩn hóa ('VNINDEX' hoặc 'HNX-INDEX').
            retrieved_at: Thời điểm thu thập.

        Returns:
            pd.DataFrame: Bảng lịch sử chỉ số.
        """
        data = raw_data.get("data") or {}
        timestamps = data.get("t") or []
        if not timestamps:
            return pd.DataFrame(columns=[
                "date", "index_code", "open", "high", "low", "close", "volume", "source", "retrieved_at"
            ])

        retrieval_time = retrieved_at or datetime.datetime.now(datetime.timezone.utc).isoformat()
        dates = [
            datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime("%Y-%m-%d")
            for ts in timestamps
        ]

        df = pd.DataFrame({
            "date": pd.to_datetime(dates),
            "index_code": standard_index_code,
            "open": pd.Series(pd.to_numeric(data.get("o"), errors="coerce")).astype(float),
            "high": pd.Series(pd.to_numeric(data.get("h"), errors="coerce")).astype(float),
            "low": pd.Series(pd.to_numeric(data.get("l"), errors="coerce")).astype(float),
            "close": pd.Series(pd.to_numeric(data.get("c"), errors="coerce")).astype(float),
            "volume": pd.Series(pd.to_numeric(data.get("v"), errors="coerce")).fillna(0).astype("int64"),
            "source": self.name,
            "retrieved_at": retrieval_time,
        })
        return df

    def crawl_indices(
        self,
        indices_config: list[dict[str, str]],
        start_ts: int,
        end_ts: int,
        raw_dir: Path | str = "data/raw/source_c_market_index",
        force_reload: bool = False,
    ) -> pd.DataFrame:
        """
        Thu thập các chỉ số được cấu hình, lưu trữ phản hồi thô và trả về DataFrame gộp.

        Args:
            indices_config: Danh sách cấu hình chỉ số (ví dụ: [{'code': 'VNINDEX', ...}]).
            start_ts: Unix timestamp bắt đầu.
            end_ts: Unix timestamp kết thúc.
            raw_dir: Thư mục lưu tệp thô.
            force_reload: Tải lại hay không.

        Returns:
            pd.DataFrame: Bảng chỉ số gộp.
        """
        frames: list[pd.DataFrame] = []

        for item in indices_config:
            symbol = item.get("code", "").strip().upper()
            std_code = "VNINDEX" if "VN" in symbol else "HNX-INDEX"
            raw_file = Path(raw_dir) / f"{symbol}.json"

            if raw_file.exists() and not force_reload:
                logger.info("Đọc lại chỉ số %s từ checkpoint JSON thô: %s", symbol, raw_file)
                import json
                with open(raw_file, "r", encoding="utf-8") as f:
                    raw_data = json.load(f)
            else:
                logger.info("Đang tải dữ liệu chỉ số từ API cho mã: %s", symbol)
                raw_data = self.fetch_raw(symbol, start_ts, end_ts)
                self.save_raw_json(raw_data, raw_file)

            df = self.to_dataframe(raw_data, std_code)
            frames.append(df)
            logger.info("Đã xử lý chỉ số %s: %d bản ghi", std_code, len(df))

        if not frames:
            return pd.DataFrame()

        combined_df = pd.concat(frames, ignore_index=True)
        self._records_count = len(combined_df)
        return combined_df
