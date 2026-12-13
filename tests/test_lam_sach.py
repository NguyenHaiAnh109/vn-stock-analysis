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
