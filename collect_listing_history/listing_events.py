"""Trích mốc giao dịch từ hồ sơ CafeF và tài liệu công bố."""

import re
import unicodedata
from bisect import bisect_left, bisect_right
from datetime import date, datetime


NGAY = re.compile(
    r"(?<!\d)(?:(?P<iso>20\d{2}-\d{1,2}-\d{1,2})|"
    r"(?P<d>\d{1,2})(?:\s*[/.-]\s*|\s+thang\s+)"
    r"(?P<m>\d{1,2})(?:\s*[/.-]\s*|\s+nam\s+)(?P<y>20\d{2}))(?!\d)"
)
MOC = re.compile(
    r"(?P<giao_dich_cuoi>giao dich cuoi cung|last (?:trading|transaction) (?:day|date))|"
    r"(?P<huy_niem_yet>huy (?:niem yet|dang ky giao dich)|delisting)|"
    r"(?P<giao_dich_dau>giao dich dau tien|first (?:trading|transaction) (?:day|date)|"
    r"giao dich tro lai|chinh thuc (?:duoc )?giao dich)"
)
SAN = re.compile(r"\b(HOSE|HSX|HNX|UPCOM)\b", re.IGNORECASE)
HET_CAU = re.compile(r"[.!?;]\s+")
MOC_CONG_BO = re.compile(
    r"(?P<tu_khoa>\bngay giao dich (?P<loai>dau tien|cuoi cung)\b|"
    r"\b(?:phien )?giao dich dau tien\b|\bthe first trading date\b)"
    r"(?P<mo_ta>[^.!?;\n]{1,240}?)"
    r"(?:\bla ngay\s+|:\s*(?:ngay\s+)?|\bvao ngay\s+|\bon\s+|"
    r"\bat\s+(?:hose|hsx|hnx)\s*:\s*)"
    r"(?P<ngay>\d{1,2}/\d{1,2}/\d{4}|\d{1,2}\s+thang\s+\d{1,2}\s+nam\s+20\d{2}|20\d{2}-\d{1,2}-\d{1,2})(?!\d)",
)
MOC_CAFEF = re.compile(
    r"\b(?:giao dich dau tien tai (?P<san>hose|hsx|hnx|upcom)|"
    r"ngay giao dich cuoi cung)\s*:\s*\|?\s*"
    r"(?P<ngay>\d{1,2}/\d{1,2}/\d{4}|20\d{2}-\d{1,2}-\d{1,2})(?!\d)"
)
MOC_CAFEF_FIELD = re.compile(
    r"\bngay giao dich (?P<loai>dau tien|cuoi cung)\s*:\s*\|?\s*"
    r"(?P<ngay>\d{1,2}/\d{1,2}/\d{4}|20\d{2}-\d{1,2}-\d{1,2})(?!\d)"
)
KHOI_CAFEF = re.compile(
    r"\bchi tiet giao dich dau tien tai\s+(?P<san>hose|hsx|hnx|upcom)\b"
    r"(?P<noi_dung>.*?)(?=\bchi tiet giao dich dau tien tai\b|$)"
)


def chuan_hoa_tu_khoa(van_ban: str) -> str:
    """Bỏ dấu tiếng Việt khi tìm từ khóa, giữ chỉ số để cắt trích đoạn gốc."""
    return "".join(
        unicodedata.normalize("NFD", ky_tu)[0].lower().replace("đ", "d")
        for ky_tu in van_ban
    )


def trich_moc_trong_doan(van_ban: str) -> list[dict[str, str]]:
    """Ghép ngày với từ khóa trong câu, giữ nguyên trích đoạn tiếng Việt."""
    van_ban = " ".join(van_ban.split())
    tim = chuan_hoa_tu_khoa(van_ban)
    cac_ngay = list(NGAY.finditer(tim))
    cac_moc = list(MOC.finditer(tim))
    vi_tri_moc = [moc.start() for moc in cac_moc]
    dau_cau = [0, *(m.end() for m in HET_CAU.finditer(tim))]
    cuoi_cau = [*(m.start() for m in HET_CAU.finditer(tim)), len(tim)]
    ket_qua = []
    for i, ngay in enumerate(cac_ngay):
        try:
            if ngay["iso"]:
                nam, thang, so_ngay = map(int, ngay["iso"].split("-"))
            else:
                nam, thang, so_ngay = int(ngay["y"]), int(ngay["m"]), int(ngay["d"])
            ngay_iso = date(nam, thang, so_ngay).isoformat()
        except ValueError:
            continue

        dau = max(dau_cau[bisect_right(dau_cau, ngay.start()) - 1], ngay.start() - 135)
        cuoi = min(cuoi_cau[bisect_left(cuoi_cau, ngay.end())], ngay.end() + 135)
        if i > 0:
            dau = max(dau, cac_ngay[i - 1].end())
        if i + 1 < len(cac_ngay):
            cuoi = min(cuoi, cac_ngay[i + 1].start())
        phu_hop = cac_moc[bisect_left(vi_tri_moc, dau):bisect_left(vi_tri_moc, cuoi)]
        if not phu_hop:
            continue
        moc = min(
            phu_hop,
            key=lambda m: max(ngay.start() - m.end(), m.start() - ngay.end(), 0),
        )
        doan = van_ban[dau:cuoi].strip()
        noi_dung_moc = van_ban[min(moc.start(), ngay.start()):max(moc.end(), ngay.end())]
        cac_san = {san.upper().replace("HSX", "HOSE") for san in SAN.findall(noi_dung_moc)}
        if not cac_san:
            cac_san = {san.upper().replace("HSX", "HOSE") for san in SAN.findall(doan)}
        san_goi_y = next(iter(cac_san)) if len(cac_san) == 1 else ""
        ket_qua.append({
            "ngay_goi_y": ngay_iso,
            "loai_moc": moc.lastgroup,
            "san_goi_y": san_goi_y,
            "trang_thai": "can_xac_nhan",
            "trich_doan": doan,
        })
    return ket_qua


def trich_moc(van_ban: str) -> list[dict[str, str]]:
    """Tìm các mốc khác nhau trong tài liệu, kèm đoạn gốc để đối chiếu."""
    ket_qua = {}
    cac_doan = re.split(r"\r?\n[^\S\r\n]*\r?\n", unicodedata.normalize("NFC", van_ban))
    for doan in cac_doan:
        for moc in trich_moc_trong_doan(doan):
            khoa = (moc["ngay_goi_y"], moc["loai_moc"], moc["san_goi_y"])
            ket_qua.setdefault(khoa, moc)
    return list(ket_qua.values())


def doc_moc_cong_bo(van_ban: str, ma: str) -> set[tuple[str, str, date]]:
    """Chỉ nhận câu ghi rõ mã, một sàn và ngày giao dịch đầu hoặc cuối."""
    van_ban = chuan_hoa_tu_khoa(" ".join(unicodedata.normalize("NFC", van_ban).split()))
    ket_qua = set()
    for moc in MOC_CONG_BO.finditer(van_ban):
        mo_ta = moc["mo_ta"]
        loai = _loai_moc_cong_bo(moc)
        dau_cau = max(van_ban.rfind(dau, 0, moc.start()) for dau in ".!?;") + 1
        cuoi_cau = min(
            (vi_tri for vi_tri in (van_ban.find(dau, moc.end()) for dau in ".!?;") if vi_tri >= 0),
            default=len(van_ban),
        )
        cau = van_ban[dau_cau:cuoi_cau]
        if not re.search(rf"\b{re.escape(ma.lower())}\b", cau):
            continue
        cau_den_ngay = van_ban[dau_cau:moc.end()]
        if re.search(r"\b(?:du kien|de xuat|niem yet bo sung|giao dich bo sung)\b", cau_den_ngay):
            continue
        cac_san = {san.upper().replace("HSX", "HOSE") for san in SAN.findall(cau)}
        if len(cac_san) != 1:
            continue
        san = next(iter(cac_san))
        if san not in {"HOSE", "HNX"}:
            continue
        try:
            ngay = _doc_ngay(moc["ngay"])
        except ValueError:
            continue
        ket_qua.add((san, loai, ngay))
    return ket_qua


def _loai_moc_cong_bo(moc: re.Match[str]) -> str:
    if moc["loai"]:
        return moc["loai"]
    return "dau tien"


def _doc_ngay(ngay: str) -> date:
    if "thang" in ngay:
        return datetime.strptime(ngay, "%d thang %m nam %Y").date()
    return (
        datetime.strptime(ngay, "%d/%m/%Y").date()
        if "/" in ngay else date.fromisoformat(ngay)
    )


def doc_khoang_cafef(van_ban: str) -> set[tuple[str, date, date]]:
    """Đọc cặp ngày đầu/cuối trong các bố cục hồ sơ CafeF."""
    van_ban = chuan_hoa_tu_khoa(" ".join(unicodedata.normalize("NFC", van_ban).split()))
    ket_qua = set()
    muc = re.search(r"\bchi tiet\s+(giao dich dau tien tai .+?)\bngay giao dich dau tien\s*:", van_ban)
    if muc:
        cac_moc = list(MOC_CAFEF.finditer(muc[1]))
        if any(moc["san"] for moc in cac_moc):
            moc_dau = None
            for moc in cac_moc:
                try:
                    ngay = _doc_ngay(moc["ngay"])
                except ValueError:
                    moc_dau = None
                    continue
                if moc["san"]:
                    san = moc["san"].upper().replace("HSX", "HOSE")
                    moc_dau = (san, ngay) if san in {"HOSE", "HNX"} and ngay.year != 1900 else None
                elif moc_dau is not None:
                    san, dau = moc_dau
                    if dau <= ngay:
                        ket_qua.add((san, dau, ngay))
                    moc_dau = None
            return ket_qua

    khoi = list(KHOI_CAFEF.finditer(van_ban))
    if khoi:
        for muc in khoi:
            san = muc["san"].upper().replace("HSX", "HOSE")
            if san not in {"HOSE", "HNX"}:
                continue
            dau = cuoi = None
            for moc in MOC_CAFEF_FIELD.finditer(muc["noi_dung"]):
                try:
                    ngay = _doc_ngay(moc["ngay"])
                except ValueError:
                    continue
                if moc["loai"] == "dau tien":
                    dau = ngay
                else:
                    cuoi = ngay
            if dau is not None and cuoi is not None and dau.year != 1900 and dau <= cuoi:
                ket_qua.add((san, dau, cuoi))
    return ket_qua
