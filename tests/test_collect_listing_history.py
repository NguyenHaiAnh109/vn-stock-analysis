"""Kiểm thử xuất lịch sử niêm yết từ bộ đệm cục bộ và dữ liệu dự án."""

import csv
import json
import sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from collect_listing_history.collect_listing_history import main
from collect_listing_history.config import GOC, NGUON_CONG_BO, LoiDuLieu
from collect_listing_history.listing_history import kiem_tra_lich_su
from collect_listing_history.source_documents import doc_nguon


TEP_GIA = "gia_sach_theo_phien.csv"
TEP_LOI_SUAT = "loi_suat_theo_phien.csv"
TAO_THANH_CONG = "Tạo thành công bảng lịch sử niêm yết"


@pytest.fixture
def tep_lich_su(tmp_path: Path) -> Path:
    return tmp_path / "data" / "external" / "lich_su_niem_yet.csv"


@pytest.fixture
def doi_so_mau(tmp_path: Path, tep_lich_su: Path) -> list[str]:
    """Tạo dữ liệu một mã chuyển từ HNX sang HOSE giữa hai phiên."""
    processed = tmp_path / "data" / "processed"
    processed.mkdir(parents=True)
    phien = (
        "ma,ngay,san,nguon_san\n"
        "ZZZ,2024-01-02,HNX,ho_so_hien_tai\n"
        "ZZZ,2024-01-05,HNX,ho_so_hien_tai\n"
        "ZZZ,2024-01-08,HOSE,ho_so_hien_tai\n"
        "ZZZ,2024-01-12,HOSE,ho_so_hien_tai\n"
    )
    for ten_tep in (TEP_GIA, TEP_LOI_SUAT):
        (processed / ten_tep).write_text(phien, encoding="utf-8")

    url = "https://cafef.vn/du-lieu/zzz/thong-tin-chung.chn"
    nguon = tmp_path / "nguon.csv"
    nguon.write_text(f"ma,url\nZZZ,{url}\n", encoding="utf-8")
    bo_dem = tmp_path / "cache"
    bo_dem.mkdir()
    ten_tai_lieu = sha256(url.encode()).hexdigest() + ".json"
    (bo_dem / ten_tai_lieu).write_text(
        json.dumps({"url": url, "van_ban": (
            "Chi tiết giao dịch đầu tiên tại HNX\n"
            "Ngày giao dịch đầu tiên: 01/01/2024\n"
            "Ngày giao dịch cuối cùng: 05/01/2024\n"
            "Chi tiết giao dịch đầu tiên tại HOSE\n"
            "Ngày giao dịch đầu tiên: 2024-01-08\n"
            "Ngày giao dịch cuối cùng: 2024-01-14\n"
        )}, ensure_ascii=False),
        encoding="utf-8",
    )
    return [
        "--offline", "--processed", str(processed), "--sources", str(nguon),
        "--cache-dir", str(bo_dem), "--output", str(tep_lich_su),
    ]


def chay_cli(monkeypatch: pytest.MonkeyPatch, doi_so: list[str]) -> int:
    monkeypatch.setattr(sys, "argv", ["collect_listing_history.py", *doi_so])
    return main()


@pytest.mark.parametrize(("kieu", "noi_dung"), [
    ("text/html", "<p>Niêm yết</p><script>Không lấy</script>"),
    ("text/plain", "Niêm yết"),
])
def test_tai_van_ban_va_doc_lai_tu_json(kieu: str, noi_dung: str, tmp_path: Path) -> None:
    url = "https://example.test/thong-bao"
    phien = MagicMock()
    phan_hoi = phien.get.return_value.__enter__.return_value
    phan_hoi.headers = {"Content-Type": kieu}
    phan_hoi.iter_content.return_value = [noi_dung.encode()]

    tep, van_ban = doc_nguon(phien, url, tmp_path, offline=False)

    assert tep.suffix == ".json"
    assert van_ban.strip() == "Niêm yết"
    assert json.loads(tep.read_text(encoding="utf-8")) == {"url": url, "van_ban": van_ban}
    assert doc_nguon(phien, url, tmp_path, offline=True) == (tep, van_ban)
    phien.get.assert_called_once_with(url, timeout=(10, 30), stream=True)
    assert list(tmp_path.iterdir()) == [tep]


def test_cache_pdf_tach_cac_trang(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://example.test/thong-bao.pdf"
    nguon = b"%PDF-1.7"
    phien = MagicMock()
    phan_hoi = phien.get.return_value.__enter__.return_value
    phan_hoi.headers = {"Content-Type": "application/pdf"}
    phan_hoi.iter_content.return_value = [nguon]

    def doc_pdf(lenh, *, input, **kwargs):
        trang = lenh[lenh.index("-f") + 1]
        assert lenh[-4:] == ["-l", trang, "-", "-"]
        assert input == nguon
        return MagicMock(stdout=f"Trang {trang}\n".encode())

    monkeypatch.setattr("collect_listing_history.source_documents.subprocess.run", doc_pdf)
    tep1, van_ban1 = doc_nguon(phien, url + "#page=1", tmp_path, offline=False)
    tep2, van_ban2 = doc_nguon(phien, url + "#page=2", tmp_path, offline=False)

    assert tep1 != tep2
    assert (van_ban1, van_ban2) == ("Trang 1\n", "Trang 2\n")
    assert doc_nguon(phien, url + "#page=1", tmp_path, offline=True) == (tep1, van_ban1)
    assert doc_nguon(phien, url + "#page=2", tmp_path, offline=True) == (tep2, van_ban2)
    assert [lan.args[0] for lan in phien.get.call_args_list] == [url, url]


def test_cache_json_loi_bao_offline_va_tai_lai_online(tmp_path: Path) -> None:
    url = "https://example.test/thong-bao"
    tep = tmp_path / (sha256(url.encode()).hexdigest() + ".json")
    tep.write_text('{"url":', encoding="utf-8")
    phien = MagicMock()
    phan_hoi = phien.get.return_value.__enter__.return_value
    phan_hoi.headers = {"Content-Type": "text/plain"}
    phan_hoi.iter_content.return_value = [b"Thong bao"]

    with pytest.raises(LoiDuLieu, match="Bộ đệm JSON không hợp lệ"):
        doc_nguon(phien, url, tmp_path, offline=True)
    phien.get.assert_not_called()

    assert doc_nguon(phien, url, tmp_path, offline=False) == (tep, "Thong bao")
    assert doc_nguon(phien, url, tmp_path, offline=True) == (tep, "Thong bao")
    assert list(tmp_path.iterdir()) == [tep]


@pytest.mark.parametrize("ghi_de", [False, True], ids=["tao-moi", "ghi-de"])
def test_xuat_lich_su_cat_khoang_theo_phien_chung(
    ghi_de: bool, doi_so_mau: list[str], tep_lich_su: Path,
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    doi_so = [*doi_so_mau, "--require-full-coverage"]
    if ghi_de:
        tep_lich_su.parent.mkdir(parents=True)
        tep_lich_su.write_text("nội dung cũ\n", encoding="utf-8")
        doi_so = ["export-history", *doi_so, "--overwrite"]

    assert chay_cli(monkeypatch, doi_so) == 0
    assert capsys.readouterr().out.strip() == TAO_THANH_CONG
    with tep_lich_su.open(encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream)) == [
            ["ma", "san", "tu_ngay", "den_ngay", "nguon"],
            ["ZZZ", "HNX", "2024-01-02", "2024-01-05",
             "https://cafef.vn/du-lieu/zzz/thong-tin-chung.chn"],
            ["ZZZ", "HOSE", "2024-01-08", "2024-01-12",
             "https://cafef.vn/du-lieu/zzz/thong-tin-chung.chn"],
        ]


def test_xuat_lich_su_giu_tep_cu_khi_khong_co_overwrite(
    doi_so_mau: list[str], tep_lich_su: Path,
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    tep_lich_su.parent.mkdir(parents=True)
    tep_lich_su.write_bytes(b"noi dung cu\n")

    assert chay_cli(monkeypatch, doi_so_mau) == 1
    thong_bao = capsys.readouterr()
    assert TAO_THANH_CONG not in thong_bao.out
    assert "dùng --overwrite" in thong_bao.err
    assert tep_lich_su.read_bytes() == b"noi dung cu\n"


@pytest.mark.parametrize(
    "loi, thong_bao_mong_doi",
    [
        ("lech-ngay", "Hai CSV lệch khóa mã và ngày"),
        ("lech-san", "Hai CSV lệch nhãn hoặc nguồn sàn"),
        ("thieu-phien", "Còn 1 phiên chưa có khoảng sàn từ nguồn"),
    ],
)
def test_xuat_loi_khong_ghi_de_lich_su(
    loi: str, thong_bao_mong_doi: str, tmp_path: Path, doi_so_mau: list[str],
    tep_lich_su: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    assert chay_cli(monkeypatch, doi_so_mau) == 0
    ban_dau = tep_lich_su.read_bytes()
    capsys.readouterr()

    processed = tmp_path / "data" / "processed"
    loi_suat = processed / TEP_LOI_SUAT
    noi_dung = loi_suat.read_text(encoding="utf-8")
    if loi == "lech-ngay":
        loi_suat.write_text(noi_dung.replace("2024-01-12", "2024-01-11"), encoding="utf-8")
    elif loi == "lech-san":
        loi_suat.write_text(noi_dung.replace("2024-01-05,HNX", "2024-01-05,HOSE"), encoding="utf-8")
    else:
        them_phien = noi_dung + "ZZZ,2024-01-15,HOSE,ho_so_hien_tai\n"
        for ten_tep in (TEP_GIA, TEP_LOI_SUAT):
            (processed / ten_tep).write_text(them_phien, encoding="utf-8")

    assert chay_cli(monkeypatch, [*doi_so_mau, "--overwrite", "--require-full-coverage"]) == 1
    thong_bao = capsys.readouterr()
    assert TAO_THANH_CONG not in thong_bao.out
    assert thong_bao_mong_doi in thong_bao.err
    assert tep_lich_su.read_bytes() == ban_dau


def test_kiem_tra_lich_su_tu_choi_khoang_chong_lan(tep_lich_su: Path) -> None:
    tep_lich_su.parent.mkdir(parents=True)
    tep_lich_su.write_text(
        "ma,san,tu_ngay,den_ngay\n"
        "ZZZ,HNX,2024-01-02,2024-01-08\n"
        "ZZZ,HOSE,2024-01-08,2024-01-12\n",
        encoding="utf-8",
    )

    with pytest.raises(LoiDuLieu, match="ZZZ.*chồng lấn"):
        kiem_tra_lich_su(tep_lich_su)


def test_xuat_du_111_ma_va_moc_co_trong_hai_bang_processed(
    tmp_path: Path, tep_lich_su: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    processed = GOC / "data" / "processed"
    assert chay_cli(monkeypatch, [
        "export-history", "--offline", "--processed", str(processed),
        "--sources", str(NGUON_CONG_BO), "--cache-dir", str(tmp_path / "cache-trong"),
        "--output", str(tep_lich_su),
    ]) == 0

    theo_ma = kiem_tra_lich_su(tep_lich_su)
    assert len(theo_ma) == 111
    moc = {
        (ma, ngay.isoformat())
        for ma, cac_khoang in theo_ma.items()
        for dau, cuoi, _ in cac_khoang
        for ngay in (dau, cuoi)
    }
    for ten_tep in (TEP_GIA, TEP_LOI_SUAT):
        with (processed / ten_tep).open(encoding="utf-8-sig", newline="") as stream:
            phien = {(dong["ma"], dong["ngay"]) for dong in csv.DictReader(stream)}
        assert set(theo_ma) == {ma for ma, _ in phien}
        assert moc <= phien
