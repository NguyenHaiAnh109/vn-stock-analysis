"""
Module thu thập dữ liệu giá cổ phiếu lịch sử (Source A - Stock Price Data).
Kế thừa từ DataSource, triển khai logic tải dữ liệu nến OHLCV từ SSI iBoard API,
hỗ trợ checkpoint/resume, lưu trữ phản hồi thô JSON và chuyển đổi sang DataFrame.
"""

from typing import Any
import datetime
import logging
from pathlib import Path
import numpy as np
import pandas as pd

from .data_source import DataSource
from .exceptions import APIResponseError

logger = logging.getLogger(__name__)


class StockPriceCrawler(DataSource):
    """
    Crawler thu thập dữ liệu giá lịch sử của cổ phiếu HOSE và HNX.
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
            name="SSI iBoard API - Stock Price",
            base_url=base_url,
            timeout=timeout,
            retry_count=retry_count,
            delay_seconds=delay_seconds,
            user_agent=user_agent,
        )
        self._cached_dfs: dict[str, pd.DataFrame] = {}

    def fetch_raw(
        self,
        ticker: str,
        start_ts: int,
        end_ts: int,
        resolution: str = "D",
    ) -> dict[str, Any]:
        """
        Gọi API SSI lấy dữ liệu nến giá lịch sử dạng JSON nguyên bản.

        Args:
            ticker: Mã cổ phiếu (ví dụ 'FPT').
            start_ts: Unix timestamp bắt đầu.
            end_ts: Unix timestamp kết thúc.
            resolution: Khung thời gian ('D' cho ngày).

        Returns:
            dict: Dữ liệu phản hồi nguyên bản từ API.
        """
        symbol = ticker.strip().upper()
        params = {
            "symbol": symbol,
            "resolution": resolution,
            "from": start_ts,
            "to": end_ts,
        }
        response = self.request_with_retry(self._base_url, params=params)
        payload = response.json()

        if payload.get("code") != "SUCCESS" and "data" not in payload:
            raise APIResponseError(
                f"API SSI trả về trạng thái không hợp lệ cho mã {symbol}",
                {"payload": payload}
            )
        return payload

    def to_dataframe(
        self,
        raw_data: dict[str, Any],
        ticker: str,
        retrieved_at: str | None = None,
    ) -> pd.DataFrame:
        """
        Chuyển đổi phản hồi JSON thô sang pandas DataFrame có cấu trúc chuẩn.

        Args:
            raw_data: Dữ liệu JSON thô từ API.
            ticker: Mã cổ phiếu.
            retrieved_at: Thời điểm thu thập ISO 8601.

        Returns:
            pd.DataFrame: Bảng dữ liệu giá cổ phiếu.
        """
        data = raw_data.get("data") or {}
        timestamps = data.get("t") or []

        if not timestamps:
            logger.warning("Không có bản ghi giá nào cho mã %s", ticker)
            return pd.DataFrame(columns=[
                "ticker", "date", "open", "high", "low", "close",
                "adjusted_close", "volume", "source", "retrieved_at"
            ])

        retrieval_time = retrieved_at or datetime.datetime.now(datetime.timezone.utc).isoformat()
        symbol = ticker.strip().upper()

        dates = [
            datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime("%Y-%m-%d")
            for ts in timestamps
        ]

        df = pd.DataFrame({
            "ticker": symbol,
            "date": pd.to_datetime(dates),
            "open": pd.Series(pd.to_numeric(data.get("o"), errors="coerce")).astype(float),
            "high": pd.Series(pd.to_numeric(data.get("h"), errors="coerce")).astype(float),
            "low": pd.Series(pd.to_numeric(data.get("l"), errors="coerce")).astype(float),
            "close": pd.Series(pd.to_numeric(data.get("c"), errors="coerce")).astype(float),
            "adjusted_close": np.nan,  # Không tự tạo khi nguồn không tách riêng unadjusted
            "volume": pd.Series(pd.to_numeric(data.get("v"), errors="coerce")).fillna(0).astype("int64"),
            "source": self.name,
            "retrieved_at": retrieval_time,
        })
        return df

    def crawl_ticker(
        self,
        ticker: str,
        start_ts: int,
        end_ts: int,
        raw_dir: Path | str = "data/raw/source_a_stock_price",
        force_reload: bool = False,
    ) -> pd.DataFrame:
        """
        Thu thập dữ liệu cho 1 mã cổ phiếu, lưu tệp JSON thô và trả về DataFrame.
        Hỗ trợ checkpoint: Nếu tệp raw JSON đã tồn tại và không force_reload, sẽ đọc lại từ tệp.

        Args:
            ticker: Mã cổ phiếu.
            start_ts: Unix timestamp bắt đầu.
            end_ts: Unix timestamp kết thúc.
            raw_dir: Thư mục lưu tệp thô.
            force_reload: Có tải lại dù tệp thô đã tồn tại hay không.

        Returns:
            pd.DataFrame: Bảng dữ liệu giá.
        """
        sym = ticker.strip().upper()
        raw_path = Path(raw_dir) / f"{sym}.json"

        if raw_path.exists() and not force_reload:
            logger.info("Đọc lại từ checkpoint JSON thô đã lưu: %s", raw_path)
            import json
            with open(raw_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            df = self.to_dataframe(raw_data, sym)
        else:
            logger.info("Đang tải dữ liệu từ API cho mã: %s", sym)
            raw_data = self.fetch_raw(sym, start_ts, end_ts)
            self.save_raw_json(raw_data, raw_path)
            df = self.to_dataframe(raw_data, sym)

        self._cached_dfs[sym] = df
        return df

    def crawl_batch(
        self,
        tickers: list[str],
        start_ts: int,
        end_ts: int,
        raw_dir: Path | str = "data/raw/source_a_stock_price",
        force_reload: bool = False,
    ) -> pd.DataFrame:
        """
        Thu thập dữ liệu giá cho hàng loạt mã cổ phiếu với log tiến độ và ghi nhận lỗi.

        Args:
            tickers: Danh sách mã cổ phiếu.
            start_ts: Unix timestamp bắt đầu.
            end_ts: Unix timestamp kết thúc.
            raw_dir: Thư mục lưu tệp thô.
            force_reload: Tải lại hay không.

        Returns:
            pd.DataFrame: DataFrame gộp toàn bộ các mã thu thập thành công.
        """
        frames: list[pd.DataFrame] = []
        errors: dict[str, str] = {}
        total = len(tickers)

        logger.info("Bắt đầu thu thập hàng loạt cho %d mã cổ phiếu...", total)

        for idx, ticker in enumerate(tickers, start=1):
            sym = ticker.strip().upper()
            try:
                df = self.crawl_ticker(sym, start_ts, end_ts, raw_dir=raw_dir, force_reload=force_reload)
                if not df.empty:
                    frames.append(df)
                    logger.info("[%d/%d] Thành công %s: %d bản ghi", idx, total, sym, len(df))
                else:
                    errors[sym] = "Dữ liệu trả về rỗng từ API"
                    logger.warning("[%d/%d] Rỗng %s", idx, total, sym)
            except Exception as exc:
                errors[sym] = str(exc)
                logger.error("[%d/%d] Lỗi khi tải %s: %s", idx, total, sym, exc)

        if errors:
            error_file = Path(raw_dir) / "crawl_errors.json"
            self.save_raw_json(errors, error_file)
            logger.warning("Đã ghi nhận %d mã gặp lỗi vào %s", len(errors), error_file)

        if not frames:
            logger.error("Không có mã nào thu thập thành công!")
            return pd.DataFrame()

        combined_df = pd.concat(frames, ignore_index=True)
        self._records_count = len(combined_df)
        logger.info("Thu thập hoàn tất! Tổng cộng %d bản ghi giá cổ phiếu.", self._records_count)
        return combined_df

    def __getitem__(self, ticker: str) -> pd.DataFrame:
        """Truy xuất DataFrame trong bộ nhớ cache theo mã cổ phiếu."""
        sym = ticker.strip().upper()
        if sym not in self._cached_dfs:
            raise KeyError(f"Chưa có dữ liệu cache cho mã: {sym}")
        return self._cached_dfs[sym]

    def __contains__(self, ticker: str) -> bool:
        """Kiểm tra mã cổ phiếu đã có trong cache chưa."""
        return ticker.strip().upper() in self._cached_dfs
