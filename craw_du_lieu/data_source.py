"""
Module định nghĩa lớp cơ sở trừu tượng DataSource.
Đóng vai trò là interface chuẩn cho tất cả các nguồn dữ liệu tài chính (Stock Price, Company Profile, Market Index).
"""

from abc import ABC, abstractmethod
from typing import Any
import json
from tempfile import NamedTemporaryFile
import logging
import time
from pathlib import Path
import requests
import pandas as pd

from .exceptions import APIResponseError, RateLimitError

logger = logging.getLogger(__name__)


class DataSource(ABC):
    """
    Lớp cơ sở trừu tượng cho các nguồn dữ liệu tài chính.
    Đảm bảo tính nhất quán về cơ chế kết nối HTTP, thử lại lỗi, và chuyển đổi sang pandas DataFrame.
    """

    def __init__(
        self,
        name: str,
        base_url: str,
        timeout: int = 30,
        retry_count: int = 3,
        delay_seconds: float = 1.0,
        user_agent: str | None = None,
    ) -> None:
        """
        Khởi tạo đối tượng DataSource.

        Args:
            name: Tên định danh của nguồn dữ liệu (ví dụ: 'SSI iBoard API').
            base_url: Đường dẫn cơ sở của API endpoint.
            timeout: Thời gian chờ tối đa cho mỗi HTTP request (giây).
            retry_count: Số lần thử lại tối đa khi gặp lỗi tạm thời.
            delay_seconds: Thời gian tạm dừng giữa các request để tôn trọng rate limit.
            user_agent: Chuỗi User-Agent cho HTTP headers.
        """
        self._name = name
        self._base_url = base_url
        self._timeout = timeout
        self._retry_count = retry_count
        self._delay_seconds = delay_seconds
        self._user_agent = user_agent or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StockDataCollector/1.0"
        self._records_count = 0

    @property
    def name(self) -> str:
        """Tên nguồn dữ liệu."""
        return self._name

    @property
    def base_url(self) -> str:
        """URL cơ sở của nguồn."""
        return self._base_url

    @property
    def records_count(self) -> int:
        """Tổng số bản ghi đã thu thập được từ nguồn này."""
        return self._records_count

    def request_with_retry(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        """
        Gửi yêu cầu GET tới API với cơ chế retry và exponential backoff.

        Args:
            url: Đường dẫn API hoàn chỉnh.
            params: Các tham số truy vấn (query parameters).
            headers: Headers bổ sung nếu có.

        Returns:
            requests.Response: Đối tượng phản hồi HTTP thành công.

        Raises:
            APIResponseError: Khi request thất bại sau tất cả lần thử hoặc trả về mã lỗi HTTP.
            RateLimitError: Khi gặp mã lỗi HTTP 429 quá tần suất.
        """
        req_headers = {"User-Agent": self._user_agent}
        if headers:
            req_headers.update(headers)

        last_error: Exception | None = None

        for attempt in range(1, self._retry_count + 1):
            try:
                logger.debug("Requesting attempt %d/%d: %s with params %s", attempt, self._retry_count, url, params)
                response = requests.get(
                    url=url,
                    params=params,
                    headers=req_headers,
                    timeout=self._timeout,
                )

                if response.status_code == 429:
                    wait_time = self._delay_seconds * (2 ** attempt)
                    logger.warning("Gặp Rate Limit (HTTP 429) tại %s. Tạm dừng %s giây...", url, wait_time)
                    time.sleep(wait_time)
                    if attempt == self._retry_count:
                        raise RateLimitError(
                            f"Vượt quá giới hạn request (HTTP 429) tại {url}",
                            {"status_code": 429, "url": url}
                        )
                    continue

                if response.status_code != 200:
                    raise APIResponseError(
                        f"Máy chủ trả về mã HTTP {response.status_code} tại {url}",
                        {"status_code": response.status_code, "url": url, "body": response.text[:200]}
                    )

                # Tuân thủ delay sau mỗi request thành công
                if self._delay_seconds > 0:
                    time.sleep(self._delay_seconds)

                return response

            except (requests.RequestException, APIResponseError) as exc:
                last_error = exc
                wait_time = self._delay_seconds * (1.5 ** attempt)
                logger.warning(
                    "Thử lại lần %d/%d cho %s do lỗi: %s. Chờ %0.1fs...",
                    attempt, self._retry_count, url, exc, wait_time
                )
                time.sleep(wait_time)

        raise APIResponseError(
            f"Thất bại khi kết nối tới {url} sau {self._retry_count} lần thử.",
            {"url": url, "original_error": str(last_error)}
        )

    @staticmethod
    def save_raw_json(data: Any, file_path: Path | str) -> None:
        """
        Lưu đối tượng dữ liệu thô sang tệp JSON chuẩn UTF-8.

        Args:
            data: Dữ liệu JSON (dict hoặc list).
            file_path: Đường dẫn tệp đích.
        """
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent, delete=False
            ) as stream:
                temporary_path = Path(stream.name)
                json.dump(data, stream, ensure_ascii=False, indent=2)
            temporary_path.replace(path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
        logger.debug("Đã lưu tệp JSON thô: %s", path)

    @abstractmethod
    def fetch_raw(self, *args: Any, **kwargs: Any) -> Any:
        """
        Phương thức trừu tượng: Thu thập dữ liệu thô từ nguồn.
        Các lớp con bắt buộc phải triển khai.
        """
        pass

    @abstractmethod
    def to_dataframe(self, raw_data: Any, *args: Any, **kwargs: Any) -> pd.DataFrame:
        """
        Phương thức trừu tượng: Chuyển đổi dữ liệu thô thành pandas DataFrame có cấu trúc.
        Các lớp con bắt buộc phải triển khai.
        """
        pass

    def __repr__(self) -> str:
        """Phương thức đặc biệt biểu diễn thông tin lớp DataSource."""
        return f"{self.__class__.__name__}(name='{self._name}', base_url='{self._base_url}')"

    def __len__(self) -> int:
        """Phương thức đặc biệt trả về số lượng bản ghi đã được crawler xử lý."""
        return self._records_count
