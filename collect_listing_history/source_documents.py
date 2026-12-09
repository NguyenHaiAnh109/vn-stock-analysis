"""Tải tài liệu nguồn và lưu văn bản đã trích trong bộ đệm JSON."""

import hashlib
import json
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

import requests

from .config import LoiDuLieu


GIOI_HAN_TEP = 64 * 1024 * 1024


class VanBanHTML(HTMLParser):
    """Lấy văn bản hiển thị, bỏ mã JavaScript và CSS."""

    AN = {"script", "style", "noscript"}
    KHOI = {
        "article", "div", "header", "section", "p", "h1", "h2", "h3", "h4", "h5",
        "h6", "ul", "ol", "li", "table", "tr",
    }

    def __init__(self) -> None:
        super().__init__()
        self.doan: list[str] = []
        self._an: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.AN and self._an is None:
            self._an = tag
        if self._an is None and tag in self.KHOI:
            self.doan.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == self._an:
            self._an = None
        if self._an is None and tag in self.KHOI:
            self.doan.append("\n\n")

    def handle_data(self, data: str) -> None:
        if self._an is None:
            self.doan.append(data)


def doc_nguon(
    phien: requests.Session, url: str, thu_muc: Path, offline: bool
) -> tuple[Path, str]:
    """Trả đường dẫn cache JSON và văn bản của tài liệu nguồn."""
    dia_chi = urlsplit(url)
    if dia_chi.scheme not in {"http", "https"} or not dia_chi.hostname:
        raise LoiDuLieu("URL nguồn phải là địa chỉ HTTP hoặc HTTPS")

    khoa = hashlib.sha256(url.encode()).hexdigest()
    tep = thu_muc / f"{khoa}.json"
    try:
        return tep, _doc_bo_dem(tep, url)
    except FileNotFoundError:
        if offline:
            raise LoiDuLieu("Chưa có tài liệu này trong bộ đệm JSON") from None
    except LoiDuLieu:
        if offline:
            raise

    url_tai = dia_chi._replace(fragment="").geturl()
    van_ban = _tai_van_ban(phien, url_tai, dia_chi.fragment)
    _ghi_bo_dem(tep, url, van_ban)
    return tep, van_ban


def _doc_bo_dem(tep: Path, url: str) -> str:
    try:
        with tep.open(encoding="utf-8") as stream:
            du_lieu = json.load(stream)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LoiDuLieu(f"Bộ đệm JSON không hợp lệ: {tep.name}") from exc
    if not isinstance(du_lieu, dict) or du_lieu.get("url") != url:
        raise LoiDuLieu(f"Bộ đệm JSON không khớp URL nguồn: {tep.name}")
    van_ban = du_lieu.get("van_ban")
    if not isinstance(van_ban, str):
        raise LoiDuLieu(f"Bộ đệm JSON thiếu văn bản nguồn: {tep.name}")
    return van_ban


def _ghi_bo_dem(tep: Path, url: str, van_ban: str) -> None:
    tep.parent.mkdir(parents=True, exist_ok=True)
    tep_tam = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=tep.parent, delete=False
        ) as stream:
            tep_tam = Path(stream.name)
            json.dump({"url": url, "van_ban": van_ban}, stream, ensure_ascii=False)
            stream.write("\n")
        tep_tam.replace(tep)
    finally:
        if tep_tam is not None:
            tep_tam.unlink(missing_ok=True)


def _tai_van_ban(phien: requests.Session, url_tai: str, fragment: str) -> str:
    noi_dung = bytearray()
    with phien.get(url_tai, timeout=(10, 30), stream=True) as phan_hoi:
        phan_hoi.raise_for_status()
        kieu = phan_hoi.headers.get("Content-Type", "").lower()
        for khoi in phan_hoi.iter_content(chunk_size=65536):
            noi_dung.extend(khoi)
            if len(noi_dung) > GIOI_HAN_TEP:
                raise LoiDuLieu("Tài liệu vượt giới hạn 64 MiB")
    if not noi_dung:
        raise LoiDuLieu("Nguồn trả về tài liệu rỗng")
    if noi_dung.lstrip().startswith(b"%PDF-"):
        return _doc_pdf(noi_dung, fragment)

    la_html = "html" in kieu or noi_dung.lstrip().startswith(b"<")
    if not la_html and not kieu.startswith("text/"):
        raise LoiDuLieu(f"Định dạng tài liệu chưa hỗ trợ: {kieu or 'không rõ'}")
    van_ban = noi_dung.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    if la_html:
        parser = VanBanHTML()
        parser.feed(van_ban)
        return " ".join(parser.doan)
    return van_ban


def _doc_pdf(noi_dung: bytearray, fragment: str) -> str:
    lenh = ["pdftotext", "-layout", "-enc", "UTF-8"]
    trang = re.fullmatch(r"page=([1-9]\d*)", fragment)
    if trang:
        so_trang = trang[1]
        lenh.extend(["-f", so_trang, "-l", so_trang])
    try:
        ket_qua = subprocess.run(
            [*lenh, "-", "-"], input=noi_dung, capture_output=True, check=True, timeout=60,
        )
    except FileNotFoundError as exc:
        raise LoiDuLieu("Cần pdftotext để đọc PDF, ví dụ từ gói poppler-utils") from exc
    except subprocess.SubprocessError as exc:
        raise LoiDuLieu("Không trích được văn bản PDF") from exc
    return ket_qua.stdout.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
