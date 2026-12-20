"""Kiểm thử nhiệm vụ 2 bằng bảng giá nhỏ tạo trong bộ nhớ."""

from datetime import date
from inspect import signature
from math import sqrt

import numpy as np
import pandas as pd
import pytest

from src.vn_stock_analysis.cau_hinh import CauHinh
from src.vn_stock_analysis.lop_co_so import DuLieuError
from src.vn_stock_analysis.phan_tich import (
    BoPhanTich,
    GIA,
    tong_hop,
    tra_loi_cau_hoi,
)

COT_NHOM = ["nganh", "san", "nam"]


def tao_bang_gia(ma: str, san: str, nganh: str, gia: list[float]) -> pd.DataFrame:
    """Tạo một chuỗi giá theo lịch phiên chung của năm 2024."""
    return pd.DataFrame({
        "ma": ma,
        "san": san,
        "nganh": nganh,
        "ngay": pd.bdate_range("2024-01-02", periods=len(gia)),
        "phien": range(len(gia)),
        "gia_dong_cua_dieu_chinh": gia,
    })


@pytest.fixture
def bo_phan_tich() -> BoPhanTich:
    """Tạo bộ phân tích với các ngưỡng mặc định của dự án."""
    return BoPhanTich(CauHinh())


@pytest.fixture
def bang_hai_san() -> pd.DataFrame:
    """Tạo hai ngành đủ mẫu ở cả hai sàn với một lần tăng giá cho mỗi mã."""
    muc_tang_theo_nhom = {
        ("HOSE", "X"): (10, 30),
        ("HNX", "X"): (12, 32),
        ("HOSE", "Y"): (40, 60),
        ("HNX", "Y"): (50, 70),
    }
    return pd.concat([
        tao_bang_gia(f"{san}_{nganh}_{i}", san, nganh, [100] * 8 + [100 + muc_tang] * 118)
        for (san, nganh), muc_tang_cac_ma in muc_tang_theo_nhom.items()
        for i, muc_tang in enumerate(muc_tang_cac_ma)
    ], ignore_index=True)


def test_ham_cong_khai_dung_chu_ky() -> None:
    """Kiểm tra số lượng, tên và thứ tự tham số theo đề đồ án."""
    assert tuple(signature(tong_hop).parameters) == ("df", "theo")
    assert tuple(signature(tra_loi_cau_hoi).parameters) == ("df",)


def test_theo_ma_nam_chon_gia_hop_le_trong_hai_cua_so(bo_phan_tich: BoPhanTich) -> None:
    gia = [np.inf, 0, 100, 105, 110, 115, 118, 120, 125, 130, 0, np.nan]
    bang = tao_bang_gia("AAA", "HOSE", "X", gia).iloc[::-1].copy()
    truoc = bang.copy(deep=True)

    dong = bo_phan_tich.theo_ma_nam(bang).iloc[0]

    assert dong["phien_gia_dau"] == 2
    assert dong["phien_gia_cuoi"] == 9
    assert dong["loi_suat_nam_pct"] == pytest.approx(30)
    pd.testing.assert_frame_equal(bang, truoc)


def test_theo_ma_nam_dem_du_120_loi_suat_doc_lap_voi_moc_gia(
    bo_phan_tich: BoPhanTich,
) -> None:
    bang_du = tao_bang_gia("DU", "HOSE", "X", [100] * 8 + [110] * 117)
    bang_thieu = bang_du.assign(ma="THIEU")
    bang_du.loc[:3, "gia_dong_cua_dieu_chinh"] = np.nan
    bang_thieu.loc[:4, "gia_dong_cua_dieu_chinh"] = np.nan

    ket_qua = bo_phan_tich.theo_ma_nam(pd.concat([bang_du, bang_thieu])).set_index("ma")

    assert ket_qua.loc["DU", "so_loi_suat_ngay"] == 120
    # Độ lệch chuẩn mẫu của 120 lợi suất gồm một lần tăng 10% và 119 số 0.
    assert ket_qua.loc["DU", "bien_dong_nam_pct"] == pytest.approx(10 * sqrt(252 / 120))
    assert ket_qua.loc["DU", "loi_suat_nam_pct"] == pytest.approx(10)
    assert ket_qua.loc["THIEU", "so_loi_suat_ngay"] == 119
    assert pd.isna(ket_qua.loc["THIEU", "bien_dong_nam_pct"])
    assert pd.isna(ket_qua.loc["THIEU", "loi_suat_nam_pct"])


def test_theo_ma_nam_thieu_gia_dau_nam_van_tinh_bien_dong(
    bo_phan_tich: BoPhanTich,
) -> None:
    lich = tao_bang_gia("LICH", "HNX", "X", [100] * 126)
    ma_giao_dich_muon = lich.iloc[5:].assign(ma="MUON")
    bang = pd.concat([lich, ma_giao_dich_muon], ignore_index=True)

    dong = bo_phan_tich.theo_ma_nam(bang).set_index("ma").loc["MUON"]

    assert dong["so_loi_suat_ngay"] == 120
    assert dong["bien_dong_nam_pct"] == 0
    assert pd.isna(dong["loi_suat_nam_pct"])


@pytest.mark.parametrize(
    "so_phien_cat_dau, so_phien_cat_cuoi, moc_dau, moc_cuoi",
    [(5, 0, None, 125), (0, 5, 0, None), (2, 2, 2, 123)],
)
def test_cua_so_giu_moc_lich_khi_moi_ma_deu_thieu_phien(
    bang_hai_san: pd.DataFrame,
    so_phien_cat_dau: int,
    so_phien_cat_cuoi: int,
    moc_dau: int | None,
    moc_cuoi: int | None,
) -> None:
    """Kiểm tra giá đầu/cuối và số mã B1 khi bảng giá bị cắt theo lịch chung."""
    lich = pd.DatetimeIndex(bang_hai_san["ngay"].unique())
    bo_phan_tich = BoPhanTich(CauHinh(), lich_phien=lich)
    bang_cat = bang_hai_san.loc[
        bang_hai_san["phien"].between(so_phien_cat_dau, 125 - so_phien_cat_cuoi)
    ]

    ma_nam = bo_phan_tich.theo_ma_nam(bang_cat)

    for cot, moc in [("phien_gia_dau", moc_dau), ("phien_gia_cuoi", moc_cuoi)]:
        assert (ma_nam[cot].isna() if moc is None else ma_nam[cot].eq(moc)).all()
    b1 = bo_phan_tich.tong_hop(bang_cat, COT_NHOM)
    assert b1["so_ma_loi_suat"].eq(0 if None in (moc_dau, moc_cuoi) else 2).all()
    assert b1["so_ma_bien_dong"].eq(2).all()


def test_theo_ma_nam_tu_choi_so_phien_sai_du_nam_trong_ranh() -> None:
    """Từ chối số phiên sai ngày dù vẫn tăng dần và nằm trong ranh năm."""
    bang = tao_bang_gia("AAA", "HOSE", "X", [100, 105, 110, 115])
    lich = pd.DatetimeIndex(bang["ngay"])
    bang_sai = bang.drop(index=1)
    bang_sai.loc[2, "phien"] = 1

    with pytest.raises(DuLieuError, match="Cột phien không khớp lịch phiên tại ngày 2024-01-04"):
        BoPhanTich(CauHinh(), lich_phien=lich).theo_ma_nam(bang_sai)


def test_theo_ma_nam_tu_choi_ngay_vang_trong_lich() -> None:
    """Từ chối ngày có trong bảng giá nhưng vắng trong lịch được cung cấp."""
    bang = tao_bang_gia("AAA", "HOSE", "X", [100, 105, 110, 115])
    lich = pd.DatetimeIndex(bang["ngay"]).delete(1)

    with pytest.raises(DuLieuError, match="Ngày 2024-01-03 không có trong lịch phiên"):
        BoPhanTich(CauHinh(), lich_phien=lich).theo_ma_nam(bang)


@pytest.mark.parametrize(
    "lich",
    [
        pd.DatetimeIndex([]),
        pd.DatetimeIndex(["2024-01-02", None]),
        pd.DatetimeIndex(["2024-01-02", "2024-01-02"]),
        pd.DatetimeIndex(["2024-01-03", "2024-01-02"]),
        pd.DatetimeIndex(["2024-01-02 09:00"]),
        pd.DatetimeIndex(["2024-01-02"], tz="UTC"),
    ],
    ids=["rong", "thieu-ngay", "trung-ngay", "nguoc-thu-tu", "co-gio", "co-mui-gio"],
)
def test_bo_phan_tich_tu_choi_lich_phien_khong_hop_le(lich: pd.DatetimeIndex) -> None:
    """Từ chối lịch không dùng được để đánh số phiên nhất quán."""
    with pytest.raises(DuLieuError, match="Lịch phiên phải là DatetimeIndex"):
        BoPhanTich(CauHinh(), lich_phien=lich)


def test_theo_ma_nam_bo_cap_khong_lien_tiep_va_cap_qua_nam(
    bo_phan_tich: BoPhanTich,
) -> None:
    bang = tao_bang_gia("AAA", "HOSE", "X", [100, 200, 210, 500, 550])
    bang["ngay"] = pd.to_datetime([
        "2023-12-29", "2024-01-02", "2024-01-03", "2024-01-05", "2024-01-08",
    ])
    bang["phien"] = [0, 1, 2, 4, 5]

    ket_qua = bo_phan_tich.theo_ma_nam(bang).set_index("nam")

    assert ket_qua.loc[2023, "so_loi_suat_ngay"] == 0
    assert ket_qua.loc[2024, "so_loi_suat_ngay"] == 2


@pytest.mark.parametrize("san_cuoi", [None, "HNX"], ids=["thieu-san", "chuyen-san"])
def test_theo_ma_nam_giu_chi_tieu_khi_khong_gan_duoc_mot_san(
    bo_phan_tich: BoPhanTich, san_cuoi: str | None,
) -> None:
    bang = tao_bang_gia("AAA", "HOSE", "X", [100] * 120 + [120] * 5)
    bang.loc[124, "san"] = san_cuoi

    dong = bo_phan_tich.theo_ma_nam(bang).iloc[0]

    assert pd.isna(dong["san"])
    assert not dong["san_da_xac_minh"]
    assert dong["loi_suat_nam_pct"] == pytest.approx(20)
    assert pd.notna(dong["bien_dong_nam_pct"])
    assert tong_hop(bang, COT_NHOM).empty


def test_tong_hop_tinh_trung_vi_va_dem_ma(bang_hai_san: pd.DataFrame) -> None:
    ket_qua = tong_hop(bang_hai_san, COT_NHOM).set_index(COT_NHOM)

    assert len(ket_qua) == 4
    assert ket_qua["so_ma_loi_suat"].eq(2).all()
    assert ket_qua["so_ma_bien_dong"].eq(2).all()
    dong = ket_qua.loc[("X", "HOSE", 2024)]
    assert dong["trung_vi_loi_suat_pct"] == pytest.approx(20)
    # Hai mã tăng 10% và 30% qua một phiên trong 125 lợi suất hợp lệ.
    assert dong["trung_vi_bien_dong_pct"] == pytest.approx(20 * sqrt(252 / 125))


def test_tong_hop_dem_rieng_khi_thieu_mau_loi_suat(bang_hai_san: pd.DataFrame) -> None:
    # Mã thiếu giá trong 5 phiên cuối vẫn có đúng 120 lợi suất ngày.
    bang = bang_hai_san.loc[
        ~bang_hai_san["ma"].eq("HOSE_X_0") | bang_hai_san["phien"].lt(121)
    ]

    dong = tong_hop(bang, COT_NHOM).set_index(COT_NHOM).loc[("X", "HOSE", 2024)]

    assert dong["so_ma_loi_suat"] == 1
    assert pd.isna(dong["trung_vi_loi_suat_pct"])
    assert dong["so_ma_bien_dong"] == 2
    assert pd.notna(dong["trung_vi_bien_dong_pct"])


def test_nhom_theo_san_loai_ma_nam_thieu_san(
    bo_phan_tich: BoPhanTich, bang_hai_san: pd.DataFrame,
) -> None:
    bang = bang_hai_san.copy()
    phien_thieu_san = bang["ma"].eq("HOSE_X_0") & bang["phien"].eq(0)
    bang.loc[phien_thieu_san, "san"] = None

    nhom = bo_phan_tich.tong_hop(bang, COT_NHOM).set_index(COT_NHOM)
    dong = nhom.loc[("X", "HOSE", 2024)]
    assert dong["so_ma_loi_suat"] == dong["so_ma_bien_dong"] == 1
    assert pd.isna(dong["trung_vi_loi_suat_pct"])
    assert pd.isna(dong["trung_vi_bien_dong_pct"])
    assert bo_phan_tich.tong_hop(bang, ["nam"]).iloc[0]["so_ma_loi_suat"] == 8
    trang_thai = bo_phan_tich.phan_hoa(bang).set_index("nam")["trang_thai"]
    assert trang_thai.loc[2024] == "thieu_du_lieu"
    assert tra_loi_cau_hoi(bang)["so_ma_nam_khong_gan_duoc_mot_san"] == 1
    assert tra_loi_cau_hoi(bang)["so_ma_nam_gan_san_chua_xac_minh"] == 0


def test_phan_hoa_tinh_hai_chenh_lech_va_chi_dung_nganh_chung(
    bo_phan_tich: BoPhanTich, bang_hai_san: pd.DataFrame,
) -> None:
    nganh_mot_san = bang_hai_san.loc[bang_hai_san["ma"].str.startswith("HOSE_Y")].copy()
    nganh_mot_san["nganh"] = "Z"
    nganh_mot_san["ma"] += "_Z"
    bang = pd.concat([bang_hai_san, nganh_mot_san], ignore_index=True)

    dong = bo_phan_tich.phan_hoa(bang).set_index("nam").loc[2024]

    he_so = sqrt(252 / 125)
    assert dong["so_nganh_chung"] == 2
    # Giữa sàn = (|20 - 22| + |50 - 60|) / 2.
    assert dong["giua_san_diem_pct"] == pytest.approx(6 * he_so)
    # Giữa ngành = (|20 - 50| + |22 - 60|) / 2.
    assert dong["giua_nganh_diem_pct"] == pytest.approx(34 * he_so)
    assert dong["trang_thai"] == "nganh_manh_hon"


def test_tra_loi_cau_hoi_dem_nam_du_du_lieu(bang_hai_san: pd.DataFrame) -> None:
    ket_qua = tra_loi_cau_hoi(bang_hai_san)

    assert ket_qua["so_nam_du_du_lieu"] == 1
    assert ket_qua["so_nam_nganh_manh_hon"] == 1
    assert ket_qua["so_nam_san_manh_hon"] == 0
    assert ket_qua["so_nam_thieu_du_lieu"] == 9
    assert ket_qua["so_ma_nam_gan_san_chua_xac_minh"] == 0


@pytest.mark.parametrize(
    "cot, gia_tri, so_nganh",
    [("san", "HOSE", 0), ("nganh", "X", 1)],
    ids=["chi-mot-san", "chi-mot-nganh-chung"],
)
def test_tra_loi_cau_hoi_thieu_du_lieu_so_sanh(
    bo_phan_tich: BoPhanTich,
    bang_hai_san: pd.DataFrame,
    cot: str,
    gia_tri: str,
    so_nganh: int,
) -> None:
    bang = bang_hai_san.loc[bang_hai_san[cot].eq(gia_tri)]
    dong = bo_phan_tich.phan_hoa(bang).set_index("nam").loc[2024]
    ket_qua = tra_loi_cau_hoi(bang)

    assert dong["so_nganh_chung"] == so_nganh
    assert dong["trang_thai"] == "thieu_du_lieu"
    assert pd.isna(dong["giua_san_diem_pct"])
    assert pd.isna(dong["giua_nganh_diem_pct"])
    assert ket_qua["so_nam_du_du_lieu"] == 0
    assert ket_qua["so_nam_thieu_du_lieu"] == 10
    assert "giua_san_binh_quan_diem_pct" not in ket_qua
    assert "giua_nganh_binh_quan_diem_pct" not in ket_qua
    assert "san_tru_nganh_binh_quan_diem_pct" not in ket_qua


def test_phan_hoa_giu_nam_khong_co_dong_gia(bang_hai_san: pd.DataFrame) -> None:
    """Giữ năm vắng toàn bộ dữ liệu trong B2 và đếm là một năm thiếu dữ liệu."""
    cau_hinh = CauHinh()
    cau_hinh.tu_ngay = date(2023, 1, 1)
    cau_hinh.den_ngay = date(2025, 12, 31)
    lich = pd.bdate_range(cau_hinh.tu_ngay, cau_hinh.den_ngay)
    so_phien = bang_hai_san["phien"].nunique()
    bang = pd.concat([
        bang_hai_san.assign(ngay=lich[lich.year == nam][:so_phien][bang_hai_san["phien"]])
        for nam in (2023, 2025)
    ], ignore_index=True)
    nam_2025 = bang["ngay"].dt.year.eq(2025)
    bang.loc[nam_2025, GIA] = 100 + (bang.loc[nam_2025, GIA] - 100) * 2
    bang["phien"] = lich.get_indexer(bang["ngay"])
    bo_phan_tich = BoPhanTich(cau_hinh, lich_phien=lich)

    b2 = bo_phan_tich.phan_hoa(bang).set_index("nam")
    ket_qua = bo_phan_tich.tra_loi_cau_hoi(bang)

    assert b2.index.tolist() == [2023, 2024, 2025]
    assert b2.loc[2024, "so_nganh_chung"] == 0
    assert b2.loc[2024, ["giua_san_diem_pct", "giua_nganh_diem_pct"]].isna().all()
    assert b2.loc[2024, "trang_thai"] == "thieu_du_lieu"
    assert ket_qua["so_nam_du_du_lieu"] == 2
    assert ket_qua["so_nam_nganh_manh_hon"] == 2
    assert ket_qua["so_nam_thieu_du_lieu"] == 1
    # Năm 2025 có các mức phân hóa gấp đôi 2023, năm 2024 vắng dữ liệu.
    he_so = sqrt(252 / 125)
    assert ket_qua["giua_san_binh_quan_diem_pct"] == pytest.approx(9 * he_so)
    assert ket_qua["giua_nganh_binh_quan_diem_pct"] == pytest.approx(51 * he_so)
    assert ket_qua["san_tru_nganh_binh_quan_diem_pct"] == pytest.approx(-42 * he_so)


def test_tong_hop_bao_loi_bang_rong(bang_hai_san: pd.DataFrame) -> None:
    with pytest.raises(DuLieuError, match="Bảng giá rỗng"):
        tong_hop(bang_hai_san.iloc[:0], COT_NHOM)


def test_tong_hop_bao_loi_thieu_cot(bang_hai_san: pd.DataFrame) -> None:
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: nganh"):
        tong_hop(bang_hai_san.drop(columns="nganh"), COT_NHOM)


def test_theo_ma_nam_bao_loi_thieu_cot_phien(bang_hai_san: pd.DataFrame) -> None:
    """Cột phien là bắt buộc theo hợp đồng dữ liệu; bảng thiếu phien bị từ chối."""
    bo_pt = BoPhanTich(CauHinh())
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: phien"):
        bo_pt.theo_ma_nam(bang_hai_san.drop(columns="phien"))


@pytest.mark.parametrize(
    "phien",
    [
        pd.Series([False, True]),
        pd.Series([False, True], dtype="boolean"),
        pd.Series([0, True], dtype=object),
        pd.Series([0, np.bool_(True)], dtype=object),
    ],
    ids=["bool", "nullable-boolean", "mixed-python-bool", "mixed-numpy-bool"],
)
def test_theo_ma_nam_tu_choi_phien_boolean(
    bo_phan_tich: BoPhanTich, phien: pd.Series,
) -> None:
    """Từ chối cả cột boolean và giá trị boolean xen lẫn số nguyên."""
    bang = tao_bang_gia("AAA", "HOSE", "X", [100, 105]).assign(phien=phien)
    with pytest.raises(DuLieuError, match="phien.*boolean"):
        bo_phan_tich.theo_ma_nam(bang)


def test_tra_loi_cau_hoi_bao_loi_khi_toan_bo_gia_bi_thieu(
    bang_hai_san: pd.DataFrame,
) -> None:
    with pytest.raises(DuLieuError, match="gia_dong_cua_dieu_chinh toàn giá trị thiếu"):
        tra_loi_cau_hoi(bang_hai_san.assign(gia_dong_cua_dieu_chinh=np.nan))

def test_cung_ma_chuyen_san_giua_hai_nam(bo_phan_tich: BoPhanTich) -> None:
    truoc = tao_bang_gia("ZZPTBNEW", "HOSE", "X", [100] * 125)
    sau = truoc.assign(
        san="HNX",
        ngay=pd.bdate_range("2025-01-02", periods=len(truoc)),
        phien=truoc["phien"] + len(truoc),
    )
    bang = pd.concat([truoc, sau], ignore_index=True)
    ket_qua = bo_phan_tich.theo_ma_nam(bang)
    assert ket_qua["san"].tolist() == ["HOSE", "HNX"]
    assert ket_qua["san_da_xac_minh"].all()


def test_csv_sau_cot_va_thu_tu_dong(bang_hai_san, tmp_path, bo_phan_tich):
    from src.vn_stock_analysis.lam_sach import lam_sach
    from src.vn_stock_analysis.nap import nap_du_lieu

    tep = tmp_path / "gia.csv"
    bang_hai_san.sample(frac=1, random_state=42).to_csv(tep, index=False)
    da_nap = lam_sach(nap_du_lieu(tep))
    pd.testing.assert_frame_equal(tong_hop(bang_hai_san, COT_NHOM), tong_hop(da_nap, COT_NHOM))
    pd.testing.assert_frame_equal(
        bo_phan_tich.phan_hoa(bang_hai_san), bo_phan_tich.phan_hoa(da_nap)
    )


def test_thieu_san_toan_bo_van_tinh_theo_nganh(bang_hai_san):
    bang = bang_hai_san.assign(san=None)
    assert tong_hop(bang, COT_NHOM).empty
    pd.testing.assert_frame_equal(
        tong_hop(bang, ["nganh", "nam"]),
        tong_hop(bang_hai_san, ["nganh", "nam"]),
    )
