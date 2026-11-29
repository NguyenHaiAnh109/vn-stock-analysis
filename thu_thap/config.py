"""
Module quản lý cấu hình hệ thống (Configuration Management).
Đọc và xác thực cấu hình từ cau_hinh.yaml, hỗ trợ type hints, @property và @staticmethod.
"""

from pathlib import Path
from typing import Any
import datetime
import yaml


class CrawlerConfig:
    """
    Lớp quản lý cấu hình pipeline thu thập và xử lý dữ liệu.
    Áp dụng @property và @staticmethod để đóng gói các tham số và chuyển đổi logic.
    """

    def __init__(self, config_path: str | Path = "cau_hinh.yaml") -> None:
        """
        Khởi tạo đối tượng cấu hình từ đường dẫn tệp YAML.

        Args:
            config_path: Đường dẫn đến tệp cau_hinh.yaml.
        """
        self._config_path = Path(config_path)
        self._raw_config: dict[str, Any] = self.load_yaml(self._config_path)

    @staticmethod
    def load_yaml(file_path: Path | str) -> dict[str, Any]:
        """
        Đọc và phân tích cú pháp tệp YAML một cách an toàn.

        Args:
            file_path: Đường dẫn đến tệp YAML.

        Returns:
            dict: Dữ liệu cấu hình đã đọc.
        """
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp cấu hình tại: {path.resolve()}")
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return data or {}

    @staticmethod
    def date_to_unix_timestamp(date_str: str) -> int:
        """
        Chuyển đổi chuỗi ngày định dạng YYYY-MM-DD sang Unix timestamp (giây).

        Args:
            date_str: Chuỗi ngày, ví dụ '2016-01-01'.

        Returns:
            int: Unix timestamp tính bằng giây.
        """
        dt = datetime.datetime.strptime(date_str.strip(), "%Y-%m-%d")
        return int(dt.replace(tzinfo=datetime.timezone.utc).timestamp())

    @property
    def start_date(self) -> str:
        """Ngày bắt đầu thu thập (YYYY-MM-DD)."""
        return str(self._raw_config.get("collection_period", {}).get("start_date", "2016-01-01"))

    @property
    def end_date(self) -> str:
        """Ngày kết thúc thu thập (YYYY-MM-DD)."""
        return str(self._raw_config.get("collection_period", {}).get("end_date", "2025-12-31"))

    @property
    def start_timestamp(self) -> int:
        """Unix timestamp của ngày bắt đầu."""
        return self.date_to_unix_timestamp(self.start_date)

    @property
    def end_timestamp(self) -> int:
        """Unix timestamp của ngày kết thúc."""
        return self.date_to_unix_timestamp(self.end_date)

    @property
    def snapshot_period(self) -> tuple[int, int] | None:
        """Khoảng yêu cầu của bản dữ liệu thô đã bàn giao."""
        period = self._raw_config.get("raw_snapshot_period")
        if not period:
            return None
        return tuple(self.date_to_unix_timestamp(str(period[key])) for key in ("start_date", "end_date"))

    @property
    def tickers(self) -> list[str]:
        """Danh sách các mã cổ phiếu cần thu thập."""
        return [t.strip().upper() for t in self._raw_config.get("tickers", [])]

    @property
    def indices(self) -> list[dict[str, str]]:
        """Danh sách chỉ số thị trường cần thu thập."""
        return self._raw_config.get("indices", [])

    @property
    def exchanges(self) -> list[str]:
        """Danh sách các sàn giao dịch cần thu thập."""
        return self._raw_config.get("exchanges", ["HOSE", "HNX"])

    @property
    def timeout(self) -> int:
        """Thời gian chờ request (giây)."""
        return int(self._raw_config.get("request", {}).get("timeout", 30))

    @property
    def retry_count(self) -> int:
        """Số lần thử lại khi request gặp lỗi mạng."""
        return int(self._raw_config.get("request", {}).get("retry_count", 3))

    @property
    def delay_seconds(self) -> float:
        """Thời gian nghỉ giữa các request (giây) để tránh quá tải API."""
        return float(self._raw_config.get("request", {}).get("delay_seconds", 1.0))

    @property
    def user_agent(self) -> str:
        """User agent gửi kèm trong request header."""
        return str(self._raw_config.get("request", {}).get(
            "user_agent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AcademicResearch/1.0"
        ))

    @property
    def paths(self) -> dict[str, Path]:
        """Từ điển các đường dẫn thư mục và tệp đầu ra."""
        p_dict = self._raw_config.get("paths", {})
        return {k: Path(v) for k, v in p_dict.items()}

    @property
    def endpoints(self) -> dict[str, str]:
        """Từ điển các URL API endpoints sử dụng trong dự án."""
        return self._raw_config.get("endpoints", {})

    def __repr__(self) -> str:
        return (
            f"CrawlerConfig(tickers={len(self.tickers)}, "
            f"period='{self.start_date}' to '{self.end_date}', "
            f"delay={self.delay_seconds}s)"
        )
