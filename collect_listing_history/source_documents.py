"""Tải, lưu bộ đệm và đọc nội dung HTML, PDF hoặc TXT."""

import hashlib
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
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


def tai_nguon(
    phien: requests.Session, url: str, thu_muc: Path, offline: bool
) -> Path:
    """Lấy lại bản nguồn đã lưu hoặc tải tài liệu công khai qua HTTP."""
    dia_chi = urlsplit(url)
    if dia_chi.scheme not in {"http", "https"} or not dia_chi.hostname:
        raise LoiDuLieu("URL nguồn phải là địa chỉ HTTP hoặc HTTPS")
    url_tai = dia_chi._replace(fragment="").geturl()
    khoa = hashlib.sha256(url_tai.encode()).hexdigest()
    for duoi in (".pdf", ".html", ".txt"):
        tep = thu_muc / f"{khoa}{duoi}"
        if tep.is_file():
            return tep
    if offline:
        raise LoiDuLieu("Chưa có tài liệu này trong bộ đệm")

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
        duoi = ".pdf"
    elif "html" in kieu or noi_dung.lstrip().startswith(b"<"):
        duoi = ".html"
    elif kieu.startswith("text/"):
        duoi = ".txt"
    else:
        raise LoiDuLieu(f"Định dạng tài liệu chưa hỗ trợ: {kieu or 'không rõ'}")

    thu_muc.mkdir(parents=True, exist_ok=True)
    tep = thu_muc / f"{khoa}{duoi}"
    tep.write_bytes(noi_dung)
    return tep


def doc_van_ban(tep: Path, url: str) -> str:
    """Đọc HTML, văn bản UTF-8 hoặc PDF có lớp văn bản."""
    if tep.suffix == ".pdf":
        lenh = ["pdftotext", "-layout", "-enc", "UTF-8"]
        trang = re.fullmatch(r"page=([1-9]\d*)", urlsplit(url).fragment)
        if trang:
            so_trang = trang[1]
            lenh.extend(["-f", so_trang, "-l", so_trang])
        try:
            ket_qua = subprocess.run(
                [*lenh, str(tep), "-"], capture_output=True, text=True,
                encoding="utf-8", check=True, timeout=60,
            )
        except FileNotFoundError as exc:
            raise LoiDuLieu("Cần pdftotext để đọc PDF, ví dụ từ gói poppler-utils") from exc
        except subprocess.SubprocessError as exc:
            raise LoiDuLieu(f"Không trích được văn bản PDF: {tep.name}") from exc
        return ket_qua.stdout

    van_ban = tep.read_text(encoding="utf-8-sig", errors="replace")
    if tep.suffix == ".html":
        parser = VanBanHTML()
        parser.feed(van_ban)
        parser.close()
        return " ".join(parser.doan)
    return van_ban
