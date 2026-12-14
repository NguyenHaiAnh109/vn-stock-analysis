"""Kiểm tra hàm nạp dữ liệu bằng các tệp mẫu nhỏ."""

import json
from pathlib import Path
from shutil import copytree

import pandas as pd
import pytest

from src.vn_stock_analysis import cau_hinh
from src.vn_stock_analysis.lop_co_so import DuLieuError
from src.vn_stock_analysis.nap import nap_du_lieu


@pytest.fixture
def thu_muc_mau(monkeypatch: pytest.MonkeyPatch) -> Path:
    """Dùng cấu hình và dữ liệu mẫu trong mỗi ca kiểm thử."""
    duong_dan = Path(__file__).resolve().parent / "du_lieu_mau" / "nap"
    # CauHinh tìm tệp cấu hình và lịch sử niêm yết tính từ thư mục gốc này.
    monkeypatch.setattr(cau_hinh, "THU_MUC_GOC", duong_dan)
    return duong_dan


def test_nap_du_lieu_doc_csv_hop_le(thu_muc_mau: Path) -> None:
    bang = nap_du_lieu(thu_muc_mau / "gia_da_ghep.csv")

    assert bang["ma"].tolist() == ["ACB", "ACB"]
    assert bang["ngay"].tolist() == ["2020-12-01", "2020-12-09"]
    assert bang["san"].tolist() == ["HNX", "HOSE"]
    assert bang["nganh"].tolist() == ["FINANCIALS", "FINANCIALS"]
    assert bang["gia_dong_cua_dieu_chinh"].tolist() == [20.5, 21.0]
    assert bang["phien"].tolist() == [10, 13]


def test_nap_du_lieu_bao_loi_khi_csv_thieu_cot_phien(
    thu_muc_mau: Path, tmp_path: Path
) -> None:
    bang = pd.read_csv(thu_muc_mau / "gia_da_ghep.csv").drop(columns="phien")
    tep = tmp_path / "gia_thieu_phien.csv"
    bang.to_csv(tep, index=False)

    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: phien"):
        nap_du_lieu(tep)


def test_nap_du_lieu_bao_loi_khi_csv_thieu_cot_san(thu_muc_mau: Path) -> None:
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: san"):
        nap_du_lieu(thu_muc_mau / "gia_thieu_san.csv")


def test_nap_du_lieu_ghep_du_lieu_raw(thu_muc_mau: Path) -> None:
    bang = nap_du_lieu(thu_muc_mau / "raw")

    assert bang["ma"].tolist() == ["ACB", "ACB"]
    assert bang["ngay"].tolist() == [pd.Timestamp("2020-12-01"), pd.Timestamp("2020-12-09")]
    assert bang["gia_dong_cua_dieu_chinh"].tolist() == [20.5, 21.0]
    assert bang["nganh"].tolist() == ["FINANCIALS", "FINANCIALS"]

    # Lịch sử niêm yết cho biết ACB giao dịch ở sàn nào vào từng ngày.
    assert bang["san"].tolist() == ["HNX", "HOSE"]
    assert bang["nguon_san"].tolist() == ["lich_su_niem_yet", "lich_su_niem_yet"]

    # Chỉ số có thêm phiên 02/12, nằm giữa hai phiên có giá ACB trong mẫu.
    assert bang["phien"].tolist() == [0, 2]


@pytest.mark.parametrize(
    ("co_gia", "co_ho_so", "co_nganh"),
    [
        pytest.param(True, True, True, id="01-gia-ho-so-nganh"),
        pytest.param(True, True, False, id="02-gia-ho-so"),
        pytest.param(True, False, True, id="03-gia-nganh"),
        pytest.param(True, False, False, id="04-chi-gia"),
        pytest.param(False, True, True, id="05-ho-so-nganh"),
        pytest.param(False, True, False, id="06-chi-ho-so"),
        pytest.param(False, False, True, id="07-chi-nganh"),
    ],
)
def test_nap_du_lieu_giu_nganh_khi_thieu_ho_so(
    thu_muc_mau: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    co_gia: bool,
    co_ho_so: bool,
    co_nganh: bool,
) -> None:
    thu_muc = tmp_path / "nap"
    copytree(thu_muc_mau, thu_muc)
    monkeypatch.setattr(cau_hinh, "THU_MUC_GOC", thu_muc)
    raw = thu_muc / "raw"
    ma = "FPT"

    # ACB luôn có dữ liệu ở cả ba nguồn để kiểm tra phép ghép theo mã.
    if co_gia:
        tep_cau_hinh = thu_muc / "cau_hinh.yaml"
        cau_hinh_mau = tep_cau_hinh.read_text(encoding="utf-8")
        tep_cau_hinh.write_text(
            cau_hinh_mau.replace("tickers: [ACB]", f"tickers: [ACB, {ma}]"),
            encoding="utf-8",
        )
        gia = {"code": "SUCCESS", "data": {"t": [1607472000], "c": [57.25]}}
        (raw / "gia" / f"{ma}.json").write_text(json.dumps(gia), encoding="utf-8")

    if co_ho_so:
        tep_ho_so = raw / "ho_so" / "doanh_nghiep.json"
        ho_so = json.loads(tep_ho_so.read_text(encoding="utf-8"))
        ho_so.append({"code": ma, "floor": "HOSE", "listedDate": "2006-12-13"})
        tep_ho_so.write_text(json.dumps(ho_so), encoding="utf-8")

    if co_nganh:
        tep_nganh = raw / "ho_so" / "nganh.json"
        nganh = json.loads(tep_nganh.read_text(encoding="utf-8"))
        nganh.append({"industryLevel": "1", "englishName": "TECHNOLOGY", "codeList": ma})
        tep_nganh.write_text(json.dumps(nganh), encoding="utf-8")

    bang = nap_du_lieu(raw)

    dong_gia_mong_doi = [
        ("ACB", pd.Timestamp("2020-12-01"), 20.5),
        ("ACB", pd.Timestamp("2020-12-09"), 21.0),
    ]
    if co_gia:
        dong_gia_mong_doi.append((ma, pd.Timestamp("2020-12-09"), 57.25))
    cot_gia = ["ma", "ngay", "gia_dong_cua_dieu_chinh"]
    assert list(bang[cot_gia].sort_values(["ma", "ngay"]).itertuples(index=False, name=None)) == (
        dong_gia_mong_doi
    )

    assert bang.loc[bang["ma"].eq("ACB"), "nganh"].tolist() == ["FINANCIALS", "FINANCIALS"]
    dong_ma = bang.loc[bang["ma"].eq(ma)]
    if not co_gia:
        assert dong_ma.empty
        return

    dong = dong_ma.iloc[0]
    if co_ho_so:
        assert dong["san"] == "HOSE"
        assert dong["nguon_san"] == "ho_so_hien_tai"
    else:
        assert pd.isna(dong["san"])
        assert pd.isna(dong["nguon_san"])

    if co_nganh:
        assert dong["nganh"] == "TECHNOLOGY"
    else:
        assert pd.isna(dong["nganh"])


def test_nap_du_lieu_bao_loi_khi_so_gia_khac_so_ngay(thu_muc_mau: Path) -> None:
    with pytest.raises(DuLieuError, match="Số giá đóng cửa c không khớp số thời điểm t"):
        nap_du_lieu(thu_muc_mau / "raw_sai")
