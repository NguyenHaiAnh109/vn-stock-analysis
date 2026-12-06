"""Kiểm tra mã chứng khoán trong đường dẫn hồ sơ CafeF."""

from urllib.parse import parse_qs, urlsplit


def is_cafef_profile_for_ticker(url: str, ticker: str) -> bool:
    """Nhận dạng đường dẫn hồ sơ hiện tại và hai định dạng cũ."""
    try:
        source = urlsplit(url)
        if source.scheme not in {"http", "https"} or source.hostname not in {"cafef.vn", "www.cafef.vn"}:
            return False
    except ValueError:
        return False
    path = source.path.lower()
    ticker = ticker.lower()
    if path == "/du-lieu/dulieu.aspx":
        symbols = parse_qs(source.query, keep_blank_values=True).get("symbol", [])
        return [symbol.lower() for symbol in symbols] == [ticker]
    if path == f"/du-lieu/{ticker}/thong-tin-chung.chn":
        return True
    parts = path.split("/")
    return (
        len(parts) == 4
        and parts[1] == "du-lieu"
        and parts[2] in {"hose", "hsx", "hnx", "upcom"}
        and parts[3] == f"{ticker}-thong-tin-co-ban.chn"
    )
