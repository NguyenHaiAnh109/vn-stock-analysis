"""Kiểm tra, đối chiếu và xuất các khoảng giao dịch theo sàn."""

import csv
import sys
from bisect import bisect_left, bisect_right
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import requests

from .config import MA, LoiDuLieu
from .csv_io import doc_csv, ghi_csv
from .listing_evidence import KHOANG_NIEM_YET_DA_RASOAT
from .listing_events import doc_khoang_cafef, doc_moc_cong_bo
from .project_data import doc_cap_processed
from .source_documents import doc_van_ban, tai_nguon
from .source_urls import is_cafef_profile_for_ticker


COT_LICH_SU = ("ma", "san", "tu_ngay", "den_ngay")


def kiem_tra_lich_su(tep: Path) -> dict[str, list[tuple[date, date, str]]]:
    """Kiểm tra bốn cột mà bộ nạp dùng và phát hiện mọi khoảng chồng lấn."""
    bang = doc_csv(tep, COT_LICH_SU)
    theo_ma: dict[str, list[tuple[date, date, int]]] = {}
    co_san: dict[str, list[tuple[date, date, str]]] = {}
    for so_dong, dong in enumerate(bang, 2):
        ma = dong["ma"].upper()
        if not MA.fullmatch(ma):
            raise LoiDuLieu(f"{tep}, dòng {so_dong}: mã không hợp lệ")
        if dong["san"].upper() not in {"HOSE", "HNX"}:
            raise LoiDuLieu(
                f"{tep}, dòng {so_dong}: {ma} có sàn {dong['san']}; "
                "bộ nạp hiện chỉ hỗ trợ HOSE và HNX"
            )
        try:
            dau = date.fromisoformat(dong["tu_ngay"])
            cuoi = date.fromisoformat(dong["den_ngay"])
        except ValueError as exc:
            raise LoiDuLieu(f"Dòng {so_dong}: ngày phải có dạng YYYY-MM-DD") from exc
        if dau.isoformat() != dong["tu_ngay"] or cuoi.isoformat() != dong["den_ngay"]:
            raise LoiDuLieu(f"Dòng {so_dong}: ngày phải có dạng YYYY-MM-DD")
        if dau > cuoi:
            raise LoiDuLieu(f"Dòng {so_dong}: tu_ngay phải trước hoặc bằng den_ngay")
        theo_ma.setdefault(ma, []).append((dau, cuoi, so_dong))
        co_san.setdefault(ma, []).append((dau, cuoi, dong["san"].upper()))

    for ma, khoang in theo_ma.items():
        khoang.sort()
        for truoc, sau in zip(khoang, khoang[1:]):
            if sau[0] <= truoc[1]:
                raise LoiDuLieu(f"{ma}: khoảng ở dòng {truoc[2]} và {sau[2]} chồng lấn")
    return {ma: sorted(khoang) for ma, khoang in co_san.items()}


def doi_chieu_processed(thu_muc: Path, lich_su: Path, tep_ra: Path) -> None:
    """Xuất một dòng mỗi phiên giá, với hai loại nhãn sàn tách riêng."""
    gia = doc_cap_processed(thu_muc)
    khoang = kiem_tra_lich_su(lich_su)
    with tep_ra.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([
            "ma", "ngay", "san_lich_su", "san_processed", "nguon_san_processed", "trang_thai"
        ])
        for (ma, ngay), (san_processed, nguon_san) in sorted(gia.items()):
            san = next(
                (san for dau, cuoi, san in khoang.get(ma, ()) if dau <= ngay <= cuoi), ""
            )
            writer.writerow([
                ma, ngay.isoformat(), san, san_processed, nguon_san,
                "co_lich_su" if san else "chua_xac_minh_san",
            ])


def tao_lich_su_tu_cong_bo(
    nguon: Path, thu_muc: Path, bo_dem: Path, tep_ra: Path, *,
    offline: bool, ghi_de: bool, yeu_cau_du_phien: bool,
) -> None:
    """Đọc nguồn và xuất các khoảng giao dịch khớp phiên trong dự án."""
    if tep_ra.exists() and not ghi_de:
        raise LoiDuLieu(f"{tep_ra} đã tồn tại; dùng --overwrite để thay tệp")
    phien_gia = doc_cap_processed(thu_muc)
    phien_theo_ma: dict[str, list[date]] = {}
    for ma, ngay in sorted(phien_gia):
        phien_theo_ma.setdefault(ma, []).append(ngay)
    cac_moc: dict[tuple[str, str], dict[tuple[str, date], set[str]]] = {}
    khoang_nguon: dict[tuple[str, str, date, date], set[str]] = {}
    trang_thai: dict[str, str] = {}
    so_nguon = so_doc_duoc = so_co_moc = so_co_khoang = 0
    with requests.Session() as phien:
        for dong in doc_csv(nguon, ("ma", "url")):
            so_nguon += 1
            ma, url = dong["ma"].upper(), dong["url"]
            if ma not in phien_theo_ma:
                trang_thai[ma] = "bo_qua_khong_co_phien"
                continue
            khoang_da_ra_soat = KHOANG_NIEM_YET_DA_RASOAT.get(ma, ())
            for san, dau, cuoi, nguon_da_ra_soat in khoang_da_ra_soat:
                khoang_nguon.setdefault((ma, san, dau, cuoi), set()).update(nguon_da_ra_soat)
            try:
                la_cafef = urlsplit(url).hostname in {"cafef.vn", "www.cafef.vn"}
                if la_cafef and not is_cafef_profile_for_ticker(url, ma):
                    raise LoiDuLieu("Đường dẫn hồ sơ CafeF không khớp với mã")
                tep = tai_nguon(phien, url, bo_dem, offline)
                van_ban = doc_van_ban(tep, url)
                so_doc_duoc += 1
                if la_cafef:
                    cac_khoang_cafef = doc_khoang_cafef(van_ban)
                    for san, dau, cuoi in cac_khoang_cafef:
                        khoang_nguon.setdefault((ma, san, dau, cuoi), set()).add(url)
                    if cac_khoang_cafef:
                        so_co_khoang += 1
                    else:
                        trang_thai[ma] = "thieu_cap_moc"
                    continue
                moc = doc_moc_cong_bo(van_ban, ma)
            except (OSError, ValueError, requests.RequestException) as loi:
                if isinstance(loi, requests.HTTPError) and loi.response is not None and loi.response.status_code == 403:
                    trang_thai[ma] = "http_403"
                    if ma == "HDB" and khoang_da_ra_soat and urlsplit(url).hostname == "www.ssi.com.vn":
                        continue
                else:
                    trang_thai[ma] = "loi_nguon"
                print(f"Nguồn {trang_thai[ma]}: {ma}: {url} ({loi})", file=sys.stderr)
                continue
            if not moc:
                trang_thai[ma] = "thieu_moc"
                continue
            so_co_moc += 1
            trang_thai[ma] = "co_moc"
            for san, loai, ngay in moc:
                cac_moc.setdefault((ma, san), {}).setdefault((loai, ngay), set()).add(url)

    for (ma, san), moc in cac_moc.items():
        dau = [ngay for loai, ngay in moc if loai == "dau tien"]
        cuoi = [ngay for loai, ngay in moc if loai == "cuoi cung"]
        if len(dau) != 1 or len(cuoi) != 1 or dau[0] > cuoi[0]:
            if len(dau) == 1 and len(cuoi) == 1:
                trang_thai[ma] = "moc_mau_thuan"
            else:
                trang_thai[ma] = "thieu_cap_moc"
            continue
        tu_ngay, den_ngay = dau[0], cuoi[0]
        url = moc["dau tien", tu_ngay] | moc["cuoi cung", den_ngay]
        khoang_nguon.setdefault((ma, san, tu_ngay, den_ngay), set()).update(url)

    cac_khoang: dict[str, list[tuple[date, date, str, str]]] = {}
    khoang_khop: dict[tuple[str, date, date, str], set[str]] = {}
    for (ma, san, dau, cuoi), url in khoang_nguon.items():
        phien = phien_theo_ma[ma]
        i, j = bisect_left(phien, dau), bisect_right(phien, cuoi)
        if i < j:
            khoang_khop.setdefault((ma, phien[i], phien[j - 1], san), set()).update(url)
    for (ma, dau, cuoi, san), url in khoang_khop.items():
        cac_khoang.setdefault(ma, []).append((dau, cuoi, san, " | ".join(sorted(url))))

    so_ma_xuat = len(cac_khoang)
    so_khoang = sum(len(khoang) for khoang in cac_khoang.values())
    print(
        f"Nguồn: {so_nguon}; đọc được: {so_doc_duoc}; có mốc: {so_co_moc}; "
        f"có khoảng: {so_co_khoang}; khoảng xuất: {so_khoang}; mã xuất: {so_ma_xuat}/{len(phien_theo_ma)}",
        file=sys.stderr,
    )

    hang = []
    for ma, khoang in sorted(cac_khoang.items()):
        khoang.sort()
        if any(sau[0] <= truoc[1] for truoc, sau in zip(khoang, khoang[1:])):
            raise LoiDuLieu(f"{ma}: công bố đưa ra các khoảng sàn chồng lấn")
        hang.extend(
            {"ma": ma, "san": san, "tu_ngay": dau.isoformat(),
             "den_ngay": cuoi.isoformat(), "nguon": url}
            for dau, cuoi, san, url in khoang
        )
    if not hang:
        raise LoiDuLieu("Không tìm được cặp ngày đầu và cuối đủ căn cứ để xuất")
    if yeu_cau_du_phien:
        thieu = sum(
            not any(dau <= ngay <= cuoi for dau, cuoi, _, _ in cac_khoang.get(ma, ()))
            for ma, ngay in phien_gia
        )
        if thieu:
            raise LoiDuLieu(
                f"Có khoảng khớp phiên cho {len(cac_khoang)}/{len(phien_theo_ma)} mã. "
                f"Còn {thieu} phiên chưa có khoảng sàn từ nguồn."
            )
    tep_ra.parent.mkdir(parents=True, exist_ok=True)
    ghi_csv(tep_ra, (*COT_LICH_SU, "nguon"), hang, ghi_de)
