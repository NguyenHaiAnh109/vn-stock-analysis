"""Đọc và ghi CSV UTF-8."""

import csv
import tempfile
from pathlib import Path

from .config import LoiDuLieu


def doc_csv(
    tep: Path, cot_bat_buoc: tuple[str, ...], cot_tuy_chon: tuple[str, ...] = (),
) -> list[dict[str, str]]:
    """Đọc bảng UTF-8 và nêu số dòng khi thiếu giá trị bắt buộc."""
    with tep.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        thieu = set(cot_bat_buoc) - set(reader.fieldnames or [])
        if thieu:
            raise LoiDuLieu(f"{tep}: thiếu cột {', '.join(sorted(thieu))}")
        bang = []
        for dong in reader:
            if any(not (dong.get(cot) or "").strip() for cot in cot_bat_buoc):
                raise LoiDuLieu(f"{tep}, dòng {reader.line_num}: thiếu giá trị bắt buộc")
            bang.append({
                cot: (dong.get(cot) or "").strip()
                for cot in (*cot_bat_buoc, *cot_tuy_chon)
            })
    if not bang:
        raise LoiDuLieu(f"{tep}: bảng rỗng")
    return bang


def an_toan_csv(gia_tri: str) -> str:
    """Giữ nội dung từ tài liệu ở dạng văn bản khi mở CSV bằng bảng tính."""
    return "'" + gia_tri if gia_tri.lstrip().startswith(("=", "+", "-", "@")) else gia_tri


def ghi_csv(
    tep: Path, cot: tuple[str, ...], dong: list[dict], ghi_de: bool,
) -> None:
    """Ghi CSV mới, hoặc thay tệp cũ sau khi ghi xong nếu được yêu cầu."""
    def ghi_bang(stream) -> None:
        writer = csv.DictWriter(stream, fieldnames=cot, lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            {k: an_toan_csv(v) if isinstance(v, str) else v for k, v in hang.items()}
            for hang in dong
        )

    if not ghi_de:
        with tep.open("x", encoding="utf-8", newline="") as stream:
            ghi_bang(stream)
        return

    tep_tam = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=tep.parent, delete=False
        ) as stream:
            tep_tam = Path(stream.name)
            ghi_bang(stream)
        tep_tam.replace(tep)
    finally:
        if tep_tam is not None:
            tep_tam.unlink(missing_ok=True)
