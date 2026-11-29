"""
Module định nghĩa các ngoại lệ (custom exceptions) cho pipeline thu thập dữ liệu chứng khoán.
Tất cả ngoại lệ kế thừa từ StockAnalysisException, giúp dễ dàng phân loại và xử lý lỗi.
"""

class StockAnalysisException(Exception):
    """Lớp ngoại lệ cơ sở cho toàn bộ dự án phân tích dữ liệu chứng khoán."""
    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def __str__(self) -> str:
        if self.details:
            return f"{self.message} | Chi tiết: {self.details}"
        return self.message


class APIResponseError(StockAnalysisException):
    """Ngoại lệ phát sinh khi API trả về mã lỗi HTTP không thành công hoặc JSON bị lỗi cấu trúc."""
    pass


class RateLimitError(StockAnalysisException):
    """Ngoại lệ phát sinh khi máy chủ từ chối do vượt quá giới hạn tần suất gửi yêu cầu (HTTP 429)."""
    pass


class DataValidationError(StockAnalysisException):
    """Ngoại lệ phát sinh khi dữ liệu thu thập không vượt qua các ràng buộc chất lượng."""
    pass


class MergeError(StockAnalysisException):
    """Ngoại lệ phát sinh khi xảy ra lỗi trong quá trình kết hợp (merge) các bộ dữ liệu."""
    pass
