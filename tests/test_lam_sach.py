"""Kiểm tra các quy tắc làm sạch bằng bảng giá nhỏ."""

import pandas as pd
import pytest

from src.vn_stock_analysis.lam_sach import lam_sach, thong_ke_lam_sach
from src.vn_stock_analysis.lop_co_so import DuLieuError


def test_chuan_hoa_du_lieu():
    du_lieu = pd.DataFrame({
        "ma": [" fpt "],
        "ngay": ["2024-01-02"],
        "san": ["hsx"],
        "nganh": [" technology "],
        "gia_dong_cua_dieu_chinh": ["100.5"],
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


def test_bo_dong_khong_hop_le():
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
    })

    ket_qua = lam_sach(du_lieu)

    assert ket_qua["ngay"].tolist() == [pd.Timestamp("2024-01-02")]
    assert ket_qua["gia_dong_cua_dieu_chinh"].tolist() == [100]


def test_bo_trung_khi_cung_gia():
    du_lieu = pd.DataFrame({
        "ma": ["FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 100],
    })

    ket_qua = lam_sach(du_lieu)

    assert ket_qua["gia_dong_cua_dieu_chinh"].tolist() == [100]
    assert thong_ke_lam_sach(du_lieu, ket_qua)["ban_ghi_trung"] == 1


def test_bao_loi_khi_trung_khoa_khac_gia():
    du_lieu = pd.DataFrame({
        "ma": ["FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 110],
    })

    with pytest.raises(DuLieuError, match="nhiều giá đóng cửa khác nhau"):
        lam_sach(du_lieu)


def test_giu_khoang_trong_giua_cac_phien():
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


def test_thong_ke_lam_sach():
    du_lieu = pd.DataFrame({
        "ma": [" fpt ", "FPT", "FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02", "2024-01-03", "2024-01-04"],
        "san": ["HOSE", "HOSE", "HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY", None, "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 100, 105, "abc"],
    })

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
        ("nganh", [" technology ", " industrials "]),
    ],
    ids=["xung_dot_san", "xung_dot_nganh"],
)
def test_lam_sach_trung_khoa_cung_gia_nhung_xung_dot_nhan(
    cot: str, nhan: list[str], dao_thu_tu: bool
) -> None:
    du_lieu = pd.DataFrame({
        "ma": [" fpt ", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 100],
    })
    du_lieu[cot] = nhan
    if dao_thu_tu:
        du_lieu = du_lieu.iloc[::-1]

    with pytest.raises(DuLieuError, match=rf"FPT 2024-01-02: Mâu thuẫn cột {cot}$"):
        lam_sach(du_lieu)


@pytest.mark.parametrize(
    ("cot", "nhan", "nhan_giu_lai"),
    [
        ("san", ["KHONG_HOP_LE", "HOSE"], None),
        ("san", ["HOSE", "KHONG_HOP_LE"], "HOSE"),
        ("san", [" hsx ", "HOSE"], "HOSE"),
        ("nganh", [None, "TECHNOLOGY"], None),
        ("nganh", ["TECHNOLOGY", None], "TECHNOLOGY"),
    ],
    ids=["san_sai_truoc", "san_sai_sau", "san_bi_danh", "nganh_thieu_truoc", "nganh_thieu_sau"],
)
def test_lam_sach_trung_khoa_khong_xung_dot_nhan(
    cot: str, nhan: list[str | None], nhan_giu_lai: str | None
) -> None:
    du_lieu = pd.DataFrame({
        "ma": ["FPT", "FPT"],
        "ngay": ["2024-01-02", "2024-01-02"],
        "san": ["HOSE", "HOSE"],
        "nganh": ["TECHNOLOGY", "TECHNOLOGY"],
        "gia_dong_cua_dieu_chinh": [100, 100],
    })
    du_lieu[cot] = nhan

    ket_qua = lam_sach(du_lieu)

    assert len(ket_qua) == 1
    assert ket_qua.attrs["thong_ke_lam_sach"]["ban_ghi_trung"] == 1
    gia_tri = ket_qua[cot].iloc[0]
    if nhan_giu_lai is None:
        assert pd.isna(gia_tri)
    else:
        assert gia_tri == nhan_giu_lai
