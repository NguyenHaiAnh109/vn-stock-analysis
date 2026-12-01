"""Đọc và kiểm tra cấu hình của chương trình phân tích."""

from datetime import date
from pathlib import Path
from typing import Any

import yaml

from .lop_co_so import DuLieuError

THU_MUC_GOC = Path(__file__).resolve().parents[2]


class CauHinh:
    """Giữ cấu hình đã đọc và xác định đường dẫn từ gốc dự án."""

    def __init__(self, tep: str | Path = "cau_hinh.yaml") -> None:
        """Nạp và kiểm tra cấu hình.

        Tham so:
            tep: Đường dẫn tệp YAML, tính từ gốc dự án nếu là đường dẫn tương đối.
        Tra ve:
            Đối tượng cấu hình đã sẵn sàng để sử dụng.
        Ngoai le:
            DuLieuError: Tệp không đọc được hoặc giá trị cấu hình không hợp lệ.
        """
        self.goc = THU_MUC_GOC
        self._tep = self.goc / tep
        try:
            with self._tep.open(encoding="utf-8") as stream:
                self.du_lieu = yaml.safe_load(stream)
        except (OSError, yaml.YAMLError) as exc:
            raise DuLieuError(f"Không đọc được cấu hình {self._tep.name}: {exc}") from exc

        if not isinstance(self.du_lieu, dict):
            raise DuLieuError(f"{self._tep.name}: Nội dung phải là một bảng YAML")
        self._phan_tich = self._muc("analysis")
        self._muc("paths")
        self.tu_ngay, self.den_ngay = self._khoang_ngay()
        self._kiem_tra_phan_tich()

    def _muc(self, ten: str) -> dict[str, Any]:
        muc = self.du_lieu.get(ten)
        if not isinstance(muc, dict):
            raise DuLieuError(f"{self._tep.name}: Mục '{ten}' phải là một bảng")
        return muc

    def _khoang_ngay(self) -> tuple[date, date]:
        giai_doan = self._muc("collection_period")
        try:
            bat_dau = date.fromisoformat(str(giai_doan["start_date"]))
            ket_thuc = date.fromisoformat(str(giai_doan["end_date"]))
        except (KeyError, ValueError) as exc:
            raise DuLieuError(
                f"{self._tep.name}: collection_period cần start_date và end_date dạng YYYY-MM-DD"
            ) from exc
        if bat_dau > ket_thuc:
            raise DuLieuError(f"{self._tep.name}: start_date phải trước hoặc bằng end_date")
        return bat_dau, ket_thuc

    def _kiem_tra_phan_tich(self) -> None:
        cap_nganh = self._phan_tich.get("industry_level")
        if type(cap_nganh) is not int or cap_nganh < 1:
            raise DuLieuError(f"{self._tep.name}: analysis.industry_level phải là số nguyên dương")
        cot = self._phan_tich.get("price_columns")
        if not isinstance(cot, list) or not cot or not all(isinstance(ten, str) for ten in cot):
            raise DuLieuError(f"{self._tep.name}: analysis.price_columns phải là danh sách tên cột")
        bi_danh = self._phan_tich.get("category_aliases")
        if not isinstance(bi_danh, dict) or not all(
            isinstance(anh_xa, dict) for anh_xa in bi_danh.values()
        ):
            raise DuLieuError(f"{self._tep.name}: analysis.category_aliases phải chứa các bảng tra")

    @property
    def phan_tich(self) -> dict[str, Any]:
        """Trả về các tham số của chương trình phân tích.

        Tra ve:
            Bảng cấu hình trong mục analysis.
        """
        return self._phan_tich

    def __repr__(self) -> str:
        """Trả về tên tệp cấu hình và cấp phân ngành đang sử dụng."""
        return f"CauHinh(tep={self._tep.name!r}, cap_nganh={self.phan_tich['industry_level']})"

    def duong_dan(self, khoa: str) -> Path:
        """Tìm đường dẫn ứng với một khóa trong mục paths.

        Tham so:
            khoa: Tên khóa đường dẫn cần tìm.
        Tra ve:
            Đường dẫn tính từ gốc dự án.
        Ngoai le:
            DuLieuError: Khóa bị thiếu hoặc giá trị không phải đường dẫn tương đối.
        """
        gia_tri = self.du_lieu["paths"].get(khoa)
        if not isinstance(gia_tri, str) or not gia_tri.strip() or Path(gia_tri).is_absolute():
            raise DuLieuError(f"{self._tep.name}: paths.{khoa} phải là đường dẫn tương đối")
        return self.goc / gia_tri
