"""Giao diện dùng chung cho các bộ đọc dữ liệu."""

import json
from abc import ABC, abstractmethod
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from typing import Any

import pandas as pd


class DuLieuError(Exception):
    """Báo lỗi cấu hình, lược đồ hoặc nội dung dữ liệu của đồ án."""


class NguonDuLieu(ABC):
    """Định nghĩa cách nạp chung cho các bộ đọc SSI và VNDIRECT."""

    @abstractmethod
    def nap(self, thu_muc: Path) -> pd.DataFrame:
        """Nạp dữ liệu từ thư mục của một nguồn.

        Tham so:
            thu_muc: Thư mục chứa các tệp của nguồn.
        Tra ve:
            Bảng dữ liệu do lớp con đọc và tổ chức.
        Ngoai le:
            DuLieuError: Tệp nguồn thiếu hoặc không đúng cấu trúc.
        """

    @staticmethod
    def doc_json(tep: Path, kieu: type) -> Any:
        """Đọc JSON và kiểm tra kiểu dữ liệu ở cấp ngoài cùng.

        Tham so:
            tep: Đường dẫn tệp JSON.
            kieu: Kiểu đối tượng mong đợi, thường là dict hoặc list.
        Tra ve:
            Dữ liệu đã đọc từ tệp.
        Ngoai le:
            DuLieuError: Tệp không đọc được hoặc có kiểu khác yêu cầu.
        """
        try:
            with tep.open(encoding="utf-8") as stream:
                du_lieu = json.load(stream)
        except (OSError, ValueError) as exc:
            raise DuLieuError(f"Tệp {tep.name}: {exc}") from exc
        if not isinstance(du_lieu, kieu):
            raise DuLieuError(f"Tệp {tep.name}: Cấu trúc JSON phải là {kieu.__name__}")
        return du_lieu


def kiem_tra_cot(df: pd.DataFrame, cot: set[str]) -> None:
    """Kiểm tra bảng có đủ cột bắt buộc.

    Tham so:
        df: Bảng cần kiểm tra.
        cot: Tập tên cột bắt buộc.
    Tra ve:
        None khi có đủ cột.
    Ngoai le:
        DuLieuError: Nêu rõ các cột còn thiếu.
    """
    thieu = sorted(cot - set(df.columns))
    if thieu:
        raise DuLieuError(f"Thiếu cột bắt buộc: {', '.join(thieu)}")


def thay_tep_tu_ban_tam(nguon: Path, dich: Path) -> Path:
    """Thay tệp sau khi sao chép xong và dùng quyền kế thừa từ thư mục đích."""
    tep_tam = NamedTemporaryFile(dir=dich.parent, delete=False)
    duong_dan_tam = Path(tep_tam.name)
    try:
        with tep_tam, nguon.open("rb") as tep_nguon:
            copyfileobj(tep_nguon, tep_tam)
        return duong_dan_tam.replace(dich)
    finally:
        duong_dan_tam.unlink(missing_ok=True)
