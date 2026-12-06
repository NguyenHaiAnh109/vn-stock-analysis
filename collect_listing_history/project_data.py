"""Đọc cấu hình, dữ liệu thô và hai bảng phiên đã xử lý."""

import csv
import json
from datetime import UTC, date, datetime, time
from pathlib import Path

import yaml

from .config import GOC, MA, LoiDuLieu


def doc_cau_hinh(tep: Path) -> tuple[date, date, dict[str, Path]]:
    """Đọc kỳ thu thập và các đường dẫn dữ liệu thô trong cấu hình dự án."""
    try:
        with tep.open(encoding="utf-8") as stream:
            cau_hinh = yaml.safe_load(stream)
        giai_doan = cau_hinh["collection_period"]
        dau = date.fromisoformat(str(giai_doan["start_date"]))
        cuoi = date.fromisoformat(str(giai_doan["end_date"]))
    except (TypeError, ValueError, KeyError, yaml.YAMLError) as exc:
        raise LoiDuLieu(f"{tep}: collection_period cần start_date và end_date hợp lệ") from exc
    if dau > cuoi:
        raise LoiDuLieu(f"{tep}: start_date phải trước hoặc bằng end_date")
    paths = cau_hinh.get("paths", {})
    khoa_raw = ("raw_stock_dir", "stocks_profile_file")
    if not isinstance(paths, dict) or any(
        khoa in paths and (not isinstance(paths[khoa], str) or not paths[khoa].strip())
        for khoa in khoa_raw
    ):
        raise LoiDuLieu(f"{tep}: paths cần các đường dẫn raw hợp lệ")
    return dau, cuoi, {khoa: GOC / paths[khoa] for khoa in khoa_raw if khoa in paths}


def doc_du_lieu_du_an(
    paths: dict[str, Path], cac_ma: set[str], dau: date, cuoi: date,
) -> tuple[dict[str, set[str]], dict[str, dict[str, str]]]:
    """Đọc JSON đã lưu và dùng quy tắc ngày UTC của crawler cho chuỗi SSI."""
    from craw_du_lieu.chart_cache import read_chart, slice_chart
    from craw_du_lieu.exceptions import StockAnalysisException

    gia = {}
    if "raw_stock_dir" in paths:
        thu_muc = paths["raw_stock_dir"]
        tu_ts = int(datetime.combine(dau, time.min, UTC).timestamp())
        den_ts = int(datetime.combine(cuoi, time.min, UTC).timestamp())
        for ma in sorted(cac_ma):
            tep = thu_muc / f"{ma}.json"
            if tep.is_file():
                try:
                    payload = slice_chart(read_chart(tep), tu_ts, den_ts)
                    gia[ma] = {
                        datetime.fromtimestamp(ts, UTC).date().isoformat()
                        for ts in payload["data"]["t"]
                    }
                except (StockAnalysisException, ValueError, OverflowError) as exc:
                    raise LoiDuLieu(f"{tep.name}: chuỗi phiên SSI không hợp lệ: {exc}") from exc

    ho_so = {}
    if "stocks_profile_file" in paths:
        tep = paths["stocks_profile_file"]
        with tep.open(encoding="utf-8") as stream:
            du_lieu = json.load(stream)
        if not isinstance(du_lieu, list) or any(not isinstance(dong, dict) for dong in du_lieu):
            raise LoiDuLieu(f"{tep.name}: cần danh sách hồ sơ VNDIRECT")
        for dong in du_lieu:
            ma = str(dong.get("code") or "").strip().upper()
            if ma in cac_ma:
                if ma in ho_so:
                    raise LoiDuLieu(f"{tep.name}: hồ sơ VNDIRECT trùng mã {ma}")
                ho_so[ma] = {
                    "ngay_niem_yet_vndirect": str(dong.get("listedDate") or ""),
                    "san_hien_tai_vndirect": str(dong.get("floor") or "").strip().upper(),
                }
    return gia, ho_so


def doc_phien_processed(tep: Path) -> dict[tuple[str, date], tuple[str, str]]:
    """Đọc đúng khóa mã và ngày mà giai đoạn phân tích dùng."""
    bang: dict[tuple[str, date], tuple[str, str]] = {}
    with tep.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        thieu = {"ma", "ngay", "san", "nguon_san"} - set(reader.fieldnames or [])
        if thieu:
            raise LoiDuLieu(f"{tep}: thiếu cột {', '.join(sorted(thieu))}")
        for dong in reader:
            ma, ngay_iso = ((dong.get(cot) or "").strip() for cot in ("ma", "ngay"))
            try:
                ngay = date.fromisoformat(ngay_iso)
            except ValueError as exc:
                raise LoiDuLieu(f"{tep}, dòng {reader.line_num}: ngày không hợp lệ") from exc
            if ngay.isoformat() != ngay_iso or not MA.fullmatch(ma):
                raise LoiDuLieu(
                    f"{tep}, dòng {reader.line_num}: khóa phải có mã in hoa và ngày YYYY-MM-DD"
                )
            if "nam" in (reader.fieldnames or ()) and dong.get("nam") != str(ngay.year):
                raise LoiDuLieu(f"{tep}, dòng {reader.line_num}: năm khác với cột ngày")
            khoa = (ma, ngay)
            if khoa in bang:
                raise LoiDuLieu(f"{tep}: trùng khóa {ma} {ngay}")
            bang[khoa] = tuple((dong.get(cot) or "").strip() for cot in ("san", "nguon_san"))
    if not bang:
        raise LoiDuLieu(f"{tep}: bảng rỗng")
    return bang


def doc_cap_processed(thu_muc: Path) -> dict[tuple[str, date], tuple[str, str]]:
    """Đối chiếu khóa và nhãn sàn giữa hai bảng processed."""
    gia = doc_phien_processed(thu_muc / "gia_sach_theo_phien.csv")
    loi_suat = doc_phien_processed(thu_muc / "loi_suat_theo_phien.csv")
    chi_gia = gia.keys() - loi_suat.keys()
    chi_loi_suat = loi_suat.keys() - gia.keys()
    if chi_gia or chi_loi_suat:
        raise LoiDuLieu(
            f"Hai CSV lệch khóa mã và ngày: {len(chi_gia)} chỉ trong bảng giá, "
            f"{len(chi_loi_suat)} chỉ trong bảng lợi suất"
        )
    if gia != loi_suat:
        so_lech = sum(gia[khoa] != loi_suat[khoa] for khoa in gia)
        raise LoiDuLieu(f"Hai CSV lệch nhãn hoặc nguồn sàn trên {so_lech} phiên")
    return gia
