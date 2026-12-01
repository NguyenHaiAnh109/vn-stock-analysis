"""Checkpoint theo mã và khoảng ngày cho các chuỗi ngày SSI."""

import json
import math
import re
from pathlib import Path

import pandas as pd

from .exceptions import APIResponseError


def chart_checkpoint(directory: Path, symbol: str, start: int, end: int) -> Path:
    """Tạo đường dẫn riêng cho từng yêu cầu, tránh ghi đè khoảng khác."""
    if not re.fullmatch(r"[A-Z0-9-]+", symbol) or start > end:
        raise APIResponseError("Mã hoặc khoảng ngày không hợp lệ", {"symbol": symbol})
    return directory / f"{symbol}_{start}_{end}.json"


def read_chart(path: Path) -> dict:
    """Đọc phản hồi JSON đã lưu."""
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def validate_chart(payload: dict) -> dict:
    """Kiểm tra trạng thái và độ dài các mảng giá trước khi lưu."""
    if not isinstance(payload, dict) or payload.get("code") != "SUCCESS":
        raise APIResponseError("SSI trả về trạng thái không thành công")
    data = payload.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("t"), list):
        raise APIResponseError("Phản hồi SSI thiếu mảng thời điểm")
    length = len(data["t"])
    if length and any(
        not isinstance(data.get(key), list) or len(data[key]) != length
        for key in "ohlcv"
    ):
        raise APIResponseError("Các mảng OHLCV không cùng độ dài")
    return data


def select_dates(frame: pd.DataFrame, start: int, end: int) -> pd.DataFrame:
    """Chỉ giữ các phiên thuộc khoảng ngày yêu cầu, tính cả hai đầu."""
    first = pd.to_datetime(start, unit="s").normalize()
    last = pd.to_datetime(end, unit="s").normalize()
    selected = frame.loc[frame["date"].between(first, last)].drop_duplicates()
    if selected["date"].duplicated().any():
        raise APIResponseError("Phản hồi có nhiều bản ghi giá khác nhau cho cùng ngày")
    return selected.sort_values("date").reset_index(drop=True)


def slice_chart(payload: dict, start: int, end: int) -> dict:
    """Giới hạn JSON theo ngày UTC và loại các phiên trùng hoàn toàn."""
    data = validate_chart(payload)
    seconds_per_day = 24 * 60 * 60
    first_day = start // seconds_per_day
    last_day = end // seconds_per_day
    selected: dict[int, int] = {}
    for row, timestamp in enumerate(data["t"]):
        if type(timestamp) not in (int, float) or (
            isinstance(timestamp, float) and not math.isfinite(timestamp)
        ):
            raise APIResponseError("Chuỗi SSI có mốc thời gian Unix không hợp lệ")
        day = int(timestamp // seconds_per_day)
        if not first_day <= day <= last_day:
            continue
        previous = selected.get(day)
        if previous is None:
            selected[day] = row
        elif any(data[key][row] != data[key][previous] for key in "ohlcv"):
            raise APIResponseError("Phản hồi có nhiều bản ghi giá khác nhau cho cùng ngày")

    rows = [selected[day] for day in sorted(selected)]
    if rows == list(range(len(data["t"]))):
        return payload
    columns = {key: [data[key][row] for row in rows] for key in "tohlcv"}
    return {**payload, "data": {**data, **columns}}
