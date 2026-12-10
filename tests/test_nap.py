"""Kiểm tra hàm nạp dữ liệu bằng các tệp mẫu nhỏ."""

from pathlib import Path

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
    assert bang["gia_dong_cua"].tolist() == [20.5, 21.0]


def test_nap_du_lieu_bao_loi_khi_csv_thieu_cot_san(thu_muc_mau: Path) -> None:
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: san"):
        nap_du_lieu(thu_muc_mau / "gia_thieu_san.csv")


def test_nap_du_lieu_ghep_du_lieu_raw(thu_muc_mau: Path) -> None:
    bang = nap_du_lieu(thu_muc_mau / "raw")

    assert bang["ma"].tolist() == ["ACB", "ACB"]
    assert bang["ngay"].tolist() == [pd.Timestamp("2020-12-01"), pd.Timestamp("2020-12-09")]
    assert bang["gia_dong_cua"].tolist() == [20.5, 21.0]
    assert bang["nganh"].tolist() == ["FINANCIALS", "FINANCIALS"]

    # Lịch sử niêm yết cho biết ACB giao dịch ở sàn nào vào từng ngày.
    assert bang["san"].tolist() == ["HNX", "HOSE"]
    assert bang["nguon_san"].tolist() == ["lich_su_niem_yet", "lich_su_niem_yet"]

    # Chỉ số có thêm phiên 02/12, nằm giữa hai phiên có giá ACB trong mẫu.
    assert bang["phien"].tolist() == [0, 2]


def test_nap_du_lieu_bao_loi_khi_so_gia_khac_so_ngay(thu_muc_mau: Path) -> None:
    with pytest.raises(DuLieuError, match="Số giá đóng cửa c không khớp số thời điểm t"):
        nap_du_lieu(thu_muc_mau / "raw_sai")
