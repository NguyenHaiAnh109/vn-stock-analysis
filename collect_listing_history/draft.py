"""Xuất các mốc đề xuất để rà soát nguồn thủ công."""

import csv
from datetime import date
from pathlib import Path

import requests

from .config import CAU_HINH, MA, LoiDuLieu
from .csv_io import an_toan_csv, doc_csv
from .listing_events import trich_moc
from .project_data import doc_cau_hinh, doc_du_lieu_du_an
from .source_documents import doc_van_ban, tai_nguon


COT_NHAP = (
    "ma", "ngay_goi_y", "loai_moc", "san_goi_y", "trang_thai", "so_moc_ngoai_ky",
    "phien_gia_ssi_dau", "phien_gia_ssi_cuoi", "doi_chieu_phien_gia_ssi",
    "ngay_niem_yet_vndirect", "san_hien_tai_vndirect", "doi_chieu_ngay_niem_yet_vndirect",
    "url", "tep_nguon", "trich_doan",
)


def thu_thap(
    tep_danh_sach: Path, ban_nhap: Path, bo_dem: Path, offline: bool,
    *, cau_hinh: Path = CAU_HINH,
) -> int:
    """Xuất mốc trong kỳ theo cấu hình và ghi trạng thái của từng nguồn."""
    dau, cuoi, paths = doc_cau_hinh(cau_hinh)
    cac_nguon = doc_csv(tep_danh_sach, ("ma", "url"))
    cac_ma = {nguon["ma"].upper() for nguon in cac_nguon}
    cac_phien_ssi, ho_so_vndirect = doc_du_lieu_du_an(
        paths, {ma for ma in cac_ma if MA.fullmatch(ma)}, dau, cuoi
    )
    ban_nhap.parent.mkdir(parents=True, exist_ok=True)
    so_loi = 0
    with ban_nhap.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COT_NHAP)
        writer.writeheader()
        with requests.Session() as phien:
            for nguon in cac_nguon:
                dong = {"ma": nguon["ma"].upper(), "url": nguon["url"], "tep_nguon": ""}
                phien_gia = cac_phien_ssi.get(dong["ma"], set())
                ho_so = ho_so_vndirect.get(dong["ma"], {})
                phien_dau = min(phien_gia, default="")
                dong.update({
                    "phien_gia_ssi_dau": phien_dau,
                    "phien_gia_ssi_cuoi": max(phien_gia, default=""),
                    **ho_so,
                })
                try:
                    if not MA.fullmatch(dong["ma"]):
                        raise LoiDuLieu("Mã chứng khoán không hợp lệ")
                    tep = tai_nguon(phien, dong["url"], bo_dem, offline)
                    dong["tep_nguon"] = str(tep)
                    tim_duoc = trich_moc(doc_van_ban(tep, dong["url"]))
                    cac_moc = [
                        moc for moc in tim_duoc
                        if dau <= date.fromisoformat(moc["ngay_goi_y"]) <= cuoi
                    ]
                    ngoai_ky = len(tim_duoc) - len(cac_moc)
                    dong["so_moc_ngoai_ky"] = str(ngoai_ky)
                    if not cac_moc and tim_duoc:
                        cac_moc = [{
                            "trang_thai": "chi_co_moc_ngoai_ky",
                            "trich_doan": "Các mốc tìm được nằm ngoài kỳ thu thập. Xem tài liệu gốc.",
                        }]
                    elif not tim_duoc:
                        cac_moc = [{
                            "trang_thai": "khong_tim_thay_moc",
                            "trich_doan": "Mở tài liệu gốc để rà thủ công. PDF dạng ảnh cần OCR.",
                        }]
                except (OSError, ValueError, requests.RequestException) as exc:
                    so_loi += 1
                    cac_moc = [{"trang_thai": "loi_nguon", "trich_doan": str(exc)}]
                for moc in cac_moc:
                    hang = dong | moc
                    ngay = moc.get("ngay_goi_y")
                    if ngay:
                        if not phien_gia:
                            hang["doi_chieu_phien_gia_ssi"] = "thieu_du_lieu_gia"
                        elif ngay == phien_dau:
                            hang["doi_chieu_phien_gia_ssi"] = "trung_phien_dau"
                        elif ngay in phien_gia:
                            hang["doi_chieu_phien_gia_ssi"] = "co_phien_gia"
                        else:
                            hang["doi_chieu_phien_gia_ssi"] = "khong_co_phien_gia"
                        ngay_ho_so = ho_so.get("ngay_niem_yet_vndirect")
                        if moc["loai_moc"] == "giao_dich_dau" and ngay_ho_so:
                            hang["doi_chieu_ngay_niem_yet_vndirect"] = (
                                "trung" if ngay == ngay_ho_so else "khac"
                            )
                    writer.writerow({cot: an_toan_csv(gia_tri) for cot, gia_tri in hang.items()})
    return int(so_loi > 0)
