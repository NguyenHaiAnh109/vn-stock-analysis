"""Đường dẫn mặc định và kiểu lỗi của tool."""

import re
from pathlib import Path


GOC = Path(__file__).resolve().parents[1]
BO_DEM = GOC / "data/crawl_cache/lich_su_niem_yet"
LICH_SU = GOC / "data/external/lich_su_niem_yet.csv"
NGUON_CONG_BO = Path(__file__).resolve().with_name("nguon_lich_su_niem_yet_111_ma.csv")
CAU_HINH = GOC / "cau_hinh.yaml"
MA = re.compile(r"[A-Z0-9]{1,12}")


class LoiDuLieu(ValueError):
    """Tệp đầu vào hoặc tài liệu nguồn không dùng được."""
