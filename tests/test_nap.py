"""Kiểm tra hàm nạp dữ liệu bằng các tệp mẫu nhỏ."""

import json
from pathlib import Path
from shutil import copytree

import pandas as pd
import pytest

from src.vn_stock_analysis import cau_hinh
from src.vn_stock_analysis.cau_hinh import CauHinh
from src.vn_stock_analysis.lop_co_so import DuLieuError
from src.vn_stock_analysis.nap import nap_du_lieu, tao_bo_nap

COT_GIA = ["ma", "ngay", "san", "nganh", "gia_dong_cua_dieu_chinh", "phien"]


@pytest.fixture
def thu_muc_mau(monkeypatch: pytest.MonkeyPatch) -> Path:
    """Dùng cấu hình và dữ liệu mẫu trong mỗi ca kiểm thử."""
    duong_dan = Path(__file__).resolve().parent / "du_lieu_mau" / "nap"
    # CauHinh tìm tệp cấu hình và lịch sử niêm yết tính từ thư mục gốc này.
    monkeypatch.setattr(cau_hinh, "THU_MUC_GOC", duong_dan)
    return duong_dan


@pytest.fixture
def thu_muc_nap_tam(
    thu_muc_mau: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    thu_muc = tmp_path / "nap"
    copytree(thu_muc_mau, thu_muc)
    monkeypatch.setattr(cau_hinh, "THU_MUC_GOC", thu_muc)
    return thu_muc


def test_nap_du_lieu_doc_csv_hop_le(thu_muc_mau: Path) -> None:
    bang = nap_du_lieu(thu_muc_mau / "gia_da_ghep.csv")

    assert bang.columns.tolist() == COT_GIA
    assert bang["ma"].tolist() == ["ACB", "ACB"]
    assert bang["ngay"].tolist() == ["2020-12-01", "2020-12-09"]
    assert bang["san"].tolist() == ["HNX", "HOSE"]
    assert bang["nganh"].tolist() == ["FINANCIALS", "FINANCIALS"]
    assert bang["gia_dong_cua_dieu_chinh"].tolist() == [20.5, 21.0]
    assert bang["phien"].tolist() == [10, 13]


def test_nap_du_lieu_bo_cot_nguon_san_cu_khi_nhan_tu_lich_su(
    thu_muc_mau: Path, tmp_path: Path
) -> None:
    bang = pd.read_csv(thu_muc_mau / "gia_da_ghep.csv")
    bang["san"] = ["HNX", pd.NA]
    bang["nguon_san"] = ["lich_su_niem_yet", pd.NA]
    tep = tmp_path / "gia_cu.csv"
    bang.to_csv(tep, index=False)

    ket_qua = nap_du_lieu(tep)

    assert ket_qua.columns.tolist() == COT_GIA
    assert ket_qua.loc[0, "san"] == "HNX"
    assert ket_qua.loc[1, "san"] is pd.NA


@pytest.mark.parametrize(
    "nguon", ["ho_so_hien_tai", "khong_ro", None], ids=["du-phong", "khong-ro", "bo-trong"]
)
def test_nap_du_lieu_tu_choi_csv_cu_co_nhan_chua_xac_minh(
    thu_muc_mau: Path, tmp_path: Path, nguon: str | None
) -> None:
    bang = pd.read_csv(thu_muc_mau / "gia_da_ghep.csv").assign(nguon_san=nguon)
    tep = tmp_path / "gia_cu.csv"
    bang.to_csv(tep, index=False)

    with pytest.raises(DuLieuError, match="nhãn sàn chưa xác minh"):
        nap_du_lieu(tep)


def test_nap_du_lieu_tu_choi_csv_co_san_ngoai_cau_hinh(
    thu_muc_mau: Path, tmp_path: Path
) -> None:
    bang = pd.read_csv(thu_muc_mau / "gia_da_ghep.csv").assign(san="UPCOM")
    tep = tmp_path / "gia_ngoai_san.csv"
    bang.to_csv(tep, index=False)

    with pytest.raises(DuLieuError, match="Cột san có nhãn ngoài cấu hình"):
        nap_du_lieu(tep)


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
    assert bang.columns.tolist() == COT_GIA

    # Chỉ số có thêm phiên 02/12, nằm giữa hai phiên có giá ACB trong mẫu.
    assert bang["phien"].tolist() == [0, 2]


def test_nap_du_lieu_bao_loi_khi_thieu_tep_lich_su(thu_muc_nap_tam: Path) -> None:
    (thu_muc_nap_tam / "lich_su_niem_yet.csv").unlink()

    with pytest.raises(DuLieuError, match="Thiếu tệp lịch sử niêm yết: .*lich_su_niem_yet.csv"):
        nap_du_lieu(thu_muc_nap_tam / "raw")

    # CSV đã ghép không phụ thuộc tệp lịch sử của nhóm.
    assert nap_du_lieu(thu_muc_nap_tam / "gia_da_ghep.csv").columns.tolist() == COT_GIA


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
def test_nap_du_lieu_giu_nganh_va_gia_khi_thieu_lich_su(
    thu_muc_nap_tam: Path, co_gia: bool, co_ho_so: bool, co_nganh: bool
) -> None:
    thu_muc = thu_muc_nap_tam
    raw = thu_muc / "raw"
    ma = "ZZPT02"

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
    assert bang.columns.tolist() == COT_GIA

    if co_gia and co_ho_so and co_nganh:
        # Cả hai mã có hồ sơ và ngành, nên phép so sánh kiểm tra thứ tự ghép thực tế.
        for tep in (tep_ho_so, tep_nganh):
            cac_dong = json.loads(tep.read_text(encoding="utf-8"))
            tep.write_text(json.dumps(cac_dong[::-1]), encoding="utf-8")
        pd.testing.assert_frame_equal(nap_du_lieu(raw), bang)
    dong_ma = bang.loc[bang["ma"].eq(ma)]
    if not co_gia:
        assert dong_ma.empty
        return

    dong = dong_ma.iloc[0]
    assert dong["san"] is pd.NA

    if co_nganh:
        assert dong["nganh"] == "TECHNOLOGY"
    else:
        assert pd.isna(dong["nganh"])


def test_nap_du_lieu_bao_loi_khi_so_gia_khac_so_ngay(thu_muc_mau: Path) -> None:
    with pytest.raises(DuLieuError, match="Số giá đóng cửa c không khớp số thời điểm t"):
        nap_du_lieu(thu_muc_mau / "raw_sai")


def test_bo_nap_nap_kem_lich_tra_ve_bang_va_lich_day_du(thu_muc_mau: Path) -> None:
    bo_nap = tao_bo_nap(CauHinh())
    bang, lich_phien = bo_nap.nap_kem_lich(thu_muc_mau / "raw")

    pd.testing.assert_frame_equal(bang, nap_du_lieu(thu_muc_mau / "raw"))
    # Chỉ số có thêm phiên 2020-12-02 nằm giữa hai phiên có giá ACB.
    assert lich_phien.equals(
        pd.DatetimeIndex(["2020-12-01", "2020-12-02", "2020-12-09"])
    )
    assert bang["phien"].tolist() == [0, 2]


def test_bo_nap_nap_kem_lich_tu_choi_tep_csv(thu_muc_mau: Path) -> None:
    bo_nap = tao_bo_nap(CauHinh())
    with pytest.raises(DuLieuError, match="thư mục raw"):
        bo_nap.nap_kem_lich(thu_muc_mau / "gia_da_ghep.csv")
