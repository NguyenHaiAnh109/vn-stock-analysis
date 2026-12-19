"""Kiểm tra các quy tắc làm sạch bằng bảng giá nhỏ."""

from pathlib import Path

import pandas as pd
import pytest

from src.vn_stock_analysis.lam_sach import lam_sach, thong_ke_lam_sach
from src.vn_stock_analysis.lop_co_so import DuLieuError


def test_lam_sach_chuan_hoa_du_lieu():
    du_lieu = pd.DataFrame({
        "ma": [" fpt "],
        "ngay": ["2024-01-02"],
        "san": ["hsx"],
        "nganh": [" technology "],
        "gia_dong_cua_dieu_chinh": ["100.5"],
        "phien": [10],
    })
    ban_goc = du_lieu.copy()

    ket_qua = lam_sach(du_lieu)

    assert len(ket_qua) == 1
    dong = ket_qua.iloc[0]
    assert dong["ma"] == "FPT"
    assert dong["ngay"] == pd.Timestamp("2024-01-02")
    assert dong["san"] == "HOSE"
    assert dong["nganh"] == "TECHNOLOGY"
    assert dong["gia_dong_cua_dieu_chinh"] == 100.5
    assert dong["nam"] == 2024
    pd.testing.assert_frame_equal(du_lieu, ban_goc)


def test_lam_sach_bo_dong_khong_hop_le():
    # Chỉ dòng ngày 2024-01-02 có cả ngày và giá hợp lệ.
    du_lieu = pd.DataFrame({
        "ma": "FPT",
        "ngay": [
            "2024-01-02", "2024-01-03", "2024-01-04",
            "2024-01-05", "sai ngày", "2015-12-31",
        ],
        "san": "HOSE",
        "nganh": "TECHNOLOGY",
        "gia_dong_cua_dieu_chinh": [100, 0, -10, "abc", 105, 110],
        "phien": [10, 11, 12, 13, 14, 15],
    })

    ket_qua = lam_sach(du_lieu)

    assert ket_qua["ngay"].tolist() == [pd.Timestamp("2024-01-02")]
    assert ket_qua["gia_dong_cua_dieu_chinh"].tolist() == [100]


def test_lam_sach_bo_trung_khi_cung_gia():
    du_lieu = pd.DataFrame({
        "ma": ["FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 100],
        "phien": [10, 10],
    })

    ket_qua = lam_sach(du_lieu)

    assert ket_qua["gia_dong_cua_dieu_chinh"].tolist() == [100]
    assert thong_ke_lam_sach(du_lieu, ket_qua)["ban_ghi_trung"] == 1


def test_lam_sach_bao_loi_khi_trung_khoa_khac_gia():
    du_lieu = pd.DataFrame({
        "ma": ["FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 110],
        "phien": [10, 10],
    })

    with pytest.raises(DuLieuError, match="nhiều giá đóng cửa khác nhau"):
        lam_sach(du_lieu)


def test_lam_sach_giu_khoang_trong_giua_cac_phien():
    du_lieu = pd.DataFrame({
        "ma": ["FPT", "FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-03", "2024-01-04"],
        "san": ["HOSE", "HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 0, 110],
        "phien": [10, 11, 12],
    })

    ket_qua = lam_sach(du_lieu)

    # Phiên 11 bị bỏ vì giá bằng 0. Hai phiên còn lại giữ số thứ tự cũ.
    assert ket_qua["phien"].tolist() == [10, 12]
    assert ket_qua["gia_dong_cua_dieu_chinh"].tolist() == [100, 110]


def test_thong_ke_lam_sach_khop_dap_so_tinh_tay():
    tep_mau = Path(__file__).resolve().parent / "du_lieu_mau" / "lam_sach.csv"
    du_lieu = pd.read_csv(tep_mau)

    ket_qua = lam_sach(du_lieu)
    thong_ke = thong_ke_lam_sach(du_lieu, ket_qua)

    assert thong_ke == {
        "gia_tri_thieu": 1,       # Dòng thứ ba thiếu ngành.
        "ban_ghi_trung": 1,       # Hai dòng đầu trùng sau khi chuẩn hóa mã.
        "kieu_sai": 1,           # Giá "abc" không đổi được sang số.
        "danh_muc_chuan_hoa": 1,  # Mã " fpt " được đổi thành "FPT".
    }


@pytest.mark.parametrize("dao_thu_tu", [False, True], ids=["goc", "dao"])
@pytest.mark.parametrize(
    ("cot", "nhan"),
    [
        ("san", [" hsx ", " hnx "]),
        ("san", ["KHONG_HOP_LE", "HOSE"]),
        ("san", ["UPCOM", "HOSE"]),
        ("nganh", [" technology ", " industrials "]),
    ],
    ids=[
        "xung_dot_san",
        "san_ngoai_mien_va_hop_le",
        "san_upcom_va_hose",
        "xung_dot_nganh",
    ],
)
def test_lam_sach_trung_khoa_cung_gia_nhung_xung_dot_nhan(
    cot: str, nhan: list[str | None], dao_thu_tu: bool
) -> None:
    du_lieu = pd.DataFrame({
        "ma": [" fpt ", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 100],
        "phien": [10, 10],
    })
    du_lieu[cot] = nhan
    if dao_thu_tu:
        du_lieu = du_lieu.iloc[::-1]

    with pytest.raises(DuLieuError, match=rf"FPT 2024-01-02: Mâu thuẫn cột {cot}$"):
        lam_sach(du_lieu)


@pytest.mark.parametrize("dao_thu_tu", [False, True], ids=["goc", "dao"])
def test_lam_sach_trung_khoa_bo_sung_cheo_nhan_hop_nhat(dao_thu_tu: bool) -> None:
    du_lieu = pd.DataFrame({
        "ma": ["FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", None],
        "nganh": [None, "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 100],
        "phien": [10, 10],
    })
    if dao_thu_tu:
        du_lieu = du_lieu.iloc[::-1]

    ket_qua = lam_sach(du_lieu)

    assert len(ket_qua) == 1
    assert ket_qua.attrs["thong_ke_lam_sach"]["ban_ghi_trung"] == 1
    assert ket_qua["san"].iloc[0] == "HOSE"
    assert ket_qua["nganh"].iloc[0] == "TECHNOLOGY"


@pytest.mark.parametrize("dao_thu_tu", [False, True], ids=["goc", "dao"])
@pytest.mark.parametrize(
    ("cot", "nhan", "nhan_giu_lai"),
    [
        ("san", [" hsx ", "HOSE"], "HOSE"),
        ("san", [None, "HOSE"], "HOSE"),
        ("san", [None, None], None),
        ("san", ["KHONG_HOP_LE", None], None),
        ("nganh", [" technology ", "TECHNOLOGY"], "TECHNOLOGY"),
        ("nganh", [None, "TECHNOLOGY"], "TECHNOLOGY"),
        ("nganh", [None, None], None),
    ],
    ids=[
        "san_bi_danh",
        "san_thieu_va_hop_le",
        "san_cung_thieu",
        "san_ngoai_mien_va_thieu",
        "nganh_chuan_hoa",
        "nganh_thieu_va_hop_le",
        "nganh_cung_thieu",
    ],
)
def test_lam_sach_trung_khoa_khong_xung_dot_nhan(
    cot: str, nhan: list[str | None], nhan_giu_lai: str | None, dao_thu_tu: bool
) -> None:
    du_lieu = pd.DataFrame({
        "ma": ["FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 100],
        "phien": [10, 10],
    })
    du_lieu[cot] = nhan
    if dao_thu_tu:
        du_lieu = du_lieu.iloc[::-1]

    ket_qua = lam_sach(du_lieu)

    assert len(ket_qua) == 1
    assert ket_qua.attrs["thong_ke_lam_sach"]["ban_ghi_trung"] == 1
    gia_tri = ket_qua[cot].iloc[0]
    if nhan_giu_lai is None:
        assert pd.isna(gia_tri)
    else:
        assert gia_tri == nhan_giu_lai


@pytest.fixture
def bang_co_phien() -> pd.DataFrame:
    return pd.DataFrame({
        "ma": ["FPT", "FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-03", "2024-01-04"],
        "san": ["HOSE"] * 3,
        "nganh": ["TECHNOLOGY"] * 3,
        "gia_dong_cua_dieu_chinh": [100, 0, 110],
        "phien": ["10", "khong_hop_le", 13.0],
    })


def test_lam_sach_giu_gia_thieu_san_va_bo_nguon_cu(bang_co_phien: pd.DataFrame) -> None:
    du_lieu = bang_co_phien.iloc[[0, 2]].assign(
        san=["HOSE", pd.NA], nguon_san=["lich_su_niem_yet", pd.NA]
    )
    ban_goc = du_lieu.copy(deep=True)

    ket_qua = lam_sach(du_lieu)

    assert "nguon_san" not in ket_qua
    assert ket_qua["phien"].tolist() == [10, 13]
    assert ket_qua["gia_dong_cua_dieu_chinh"].tolist() == [100, 110]
    assert ket_qua.loc[0, "san"] == "HOSE"
    assert ket_qua.loc[1, "san"] is pd.NA
    assert thong_ke_lam_sach(du_lieu, ket_qua) == {
        "gia_tri_thieu": 1,
        "ban_ghi_trung": 0,
        "kieu_sai": 0,
        "danh_muc_chuan_hoa": 0,
    }
    pd.testing.assert_frame_equal(du_lieu, ban_goc)


def test_lam_sach_tu_choi_nhan_san_du_phong_cu(bang_co_phien: pd.DataFrame) -> None:
    du_lieu = bang_co_phien.assign(nguon_san="ho_so_hien_tai")

    with pytest.raises(DuLieuError, match="nhãn sàn chưa xác minh"):
        lam_sach(du_lieu)


def test_lam_sach_thieu_cot_phien(bang_co_phien: pd.DataFrame) -> None:
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: phien"):
        lam_sach(bang_co_phien.drop(columns="phien"))


@pytest.mark.parametrize(
    "phien",
    [None, float("nan"), -1, True, False, float("inf"), "abc", 10.5, "10.00000000000000001"],
    ids=["thieu", "nan", "am", "true", "false", "vo_cuc", "sai_kieu", "le", "le_do_chinh_xac"],
)
def test_lam_sach_bao_loi_phien_khong_hop_le(
    bang_co_phien: pd.DataFrame, phien: object
) -> None:
    bang_co_phien.loc[0, "phien"] = phien

    with pytest.raises(DuLieuError, match="Cột phien của mã FPT ngày 2024-01-02"):
        lam_sach(bang_co_phien)


@pytest.mark.parametrize("phien", [10, 9], ids=["khac_ngay_cung_phien", "phien_giam_theo_ngay"])
def test_lam_sach_bao_loi_phien_khong_tang_theo_ngay(
    bang_co_phien: pd.DataFrame, phien: int
) -> None:
    bang_co_phien.loc[2, "phien"] = phien

    with pytest.raises(DuLieuError, match="tăng nghiêm ngặt"):
        lam_sach(bang_co_phien)


@pytest.mark.parametrize("ma", ["FPT", "ACB"], ids=["trung_khoa", "khac_ma"])
def test_lam_sach_bao_loi_cung_ngay_khac_phien(bang_co_phien: pd.DataFrame, ma: str) -> None:
    dong_xung_dot = bang_co_phien.iloc[[0]].assign(ma=ma, phien=11)
    du_lieu = pd.concat([bang_co_phien, dong_xung_dot], ignore_index=True)

    with pytest.raises(DuLieuError, match="Cột phien phải có một giá trị cho ngày 2024-01-02"):
        lam_sach(du_lieu)


def test_lam_sach_chuan_hoa_phien_giu_khoang_trong_va_bang_goc(
    bang_co_phien: pd.DataFrame,
) -> None:
    dong_cung_phien = bang_co_phien.iloc[[0]].assign(ma="ACB", phien=10.0)
    du_lieu = pd.concat([bang_co_phien, dong_cung_phien], ignore_index=True)
    ban_goc = du_lieu.copy(deep=True)

    ket_qua = lam_sach(du_lieu)

    assert ket_qua["phien"].tolist() == [10, 10, 13]
    assert pd.api.types.is_integer_dtype(ket_qua["phien"])
    pd.testing.assert_frame_equal(du_lieu, ban_goc)
