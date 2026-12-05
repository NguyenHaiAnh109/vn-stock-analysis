"""Kiểm thử ba hình kết quả: dữ liệu vào, nhãn, độ phân giải và nơi ghi tệp."""

import struct

import numpy as np
import pandas as pd
import pytest

from src.vn_stock_analysis.bieu_do import (
    BoBieuDo,
    Hinh,
    HinhDongGopPhuongSai,
    HinhLoiSuatBienDong,
    HinhPhanHoa,
    ve_bieu_do,
)
from src.vn_stock_analysis.cau_hinh import CauHinh
from src.vn_stock_analysis.lop_co_so import DuLieuError
from src.vn_stock_analysis.phan_tich import BoPhanTich, BoRuiRo

TEN_TEP = {
    "h1_loi_suat_bien_dong_nganh_san.png",
    "h2_phan_hoa_theo_nam.png",
    "h3_dong_gop_phuong_sai_nganh.png",
}


def doc_png(tep) -> tuple[int, int, float]:
    """Đọc rộng, cao (điểm ảnh) và dpi ngang từ các khối IHDR và pHYs của PNG."""
    du_lieu = tep.read_bytes()
    assert du_lieu[:8] == b"\x89PNG\r\n\x1a\n"
    rong, cao = struct.unpack(">II", du_lieu[16:24])
    vi_tri = du_lieu.index(b"pHYs") + 4
    diem_tren_met = struct.unpack(">I", du_lieu[vi_tri:vi_tri + 4])[0]
    return rong, cao, diem_tren_met * 0.0254


@pytest.fixture
def bang_nganh_san() -> pd.DataFrame:
    """Hai ngành × hai sàn × ba năm; (Y, HNX) chỉ có 2 năm nên không đủ để vẽ."""
    dong = []
    for nam in (2023, 2024, 2025):
        for nganh, san, ls, bd in [
            ("X", "HOSE", 10.0 + nam % 5, 30.0), ("X", "HNX", 5.0, 40.0),
            ("Y", "HOSE", -8.0, 35.0), ("Y", "HNX", 2.0, 50.0),
        ]:
            if (nganh, san, nam) == ("Y", "HNX", 2023):
                ls = bd = np.nan
            if (nganh, san, nam) == ("Y", "HNX", 2024):
                ls = bd = np.nan
            dong.append({"nganh": nganh, "san": san, "nam": nam,
                         "trung_vi_loi_suat_pct": ls, "trung_vi_bien_dong_pct": bd})
    return pd.DataFrame(dong)


@pytest.fixture
def bang_phan_hoa() -> pd.DataFrame:
    """Ba năm, một năm thiếu dữ liệu so sánh."""
    return pd.DataFrame({
        "nam": [2023, 2024, 2025],
        "so_nganh_chung": [3, 3, 1],
        "giua_san_diem_pct": [4.0, 2.5, np.nan],
        "giua_nganh_diem_pct": [9.0, 6.0, np.nan],
        "trang_thai": ["nganh_manh_hon", "nganh_manh_hon", "thieu_du_lieu"],
    })


@pytest.fixture
def bang_dong_gop() -> pd.DataFrame:
    """Ba ngành, một ngành có đóng góp âm."""
    return pd.DataFrame({
        "nganh": ["X", "Y", "Z"],
        "so_ma": [5, 3, 2],
        "ty_trong_binh_quan_pct": [50.0, 30.0, 20.0],
        "dong_gop_pct": [80.0, 25.0, -5.0],
        "hang": [1, 2, 3],
        "trang_thai": "hop_le",
    })


@pytest.fixture
def bang_gia_tong_hop() -> pd.DataFrame:
    """Bảng giá sạch nhỏ: 4 nhóm ngành–sàn × 8 mã, 126 phiên của năm 2024."""
    rng = np.random.default_rng(20262)
    ngay = pd.bdate_range("2024-01-02", periods=126)
    cac_bang = []
    for san in ("HOSE", "HNX"):
        for nganh in ("X", "Y"):
            for i in range(8):
                gia = 100 * np.cumprod(1 + rng.normal(0, 0.02, len(ngay)))
                cac_bang.append(pd.DataFrame({
                    "ma": f"{san}_{nganh}_{i}", "ngay": ngay, "phien": range(len(ngay)),
                    "san": san, "nganh": nganh, "gia_dong_cua": gia,
                    "nguon_san": "lich_su_niem_yet",
                }))
    return pd.concat(cac_bang, ignore_index=True)


def test_ve_bieu_do_ghi_ba_png_dung_thu_muc_va_dung_dpi(
    tmp_path, bang_gia_tong_hop: pd.DataFrame,
) -> None:
    truoc = bang_gia_tong_hop.copy(deep=True)
    ra = tmp_path / "hinh"

    duong_dan = ve_bieu_do(bang_gia_tong_hop, ra)

    assert {p.name for p in duong_dan} == TEN_TEP
    assert all(p.parent == ra for p in duong_dan)
    assert {p.name for p in ra.iterdir()} == TEN_TEP
    assert [p.name for p in tmp_path.iterdir()] == ["hinh"]
    for tep in duong_dan:
        rong, cao, dpi = doc_png(tep)
        assert dpi == pytest.approx(150, abs=0.5)
        assert rong > 1000 and cao > 600
    pd.testing.assert_frame_equal(bang_gia_tong_hop, truoc)


def test_ve_bieu_do_chay_lai_cho_cung_ten_tep_va_kich_thuoc(
    tmp_path, bang_gia_tong_hop: pd.DataFrame,
) -> None:
    lan_mot = ve_bieu_do(bang_gia_tong_hop, tmp_path / "a")
    lan_hai = ve_bieu_do(bang_gia_tong_hop, tmp_path / "b")

    assert [p.name for p in lan_mot] == [p.name for p in lan_hai]
    assert [doc_png(p)[:2] for p in lan_mot] == [doc_png(p)[:2] for p in lan_hai]


def test_ve_bieu_do_bao_loi_bang_rong_va_khong_tao_thu_muc(
    tmp_path, bang_gia_tong_hop: pd.DataFrame,
) -> None:
    ra = tmp_path / "hinh"

    with pytest.raises(DuLieuError, match="Bảng giá rỗng"):
        ve_bieu_do(bang_gia_tong_hop.iloc[:0], ra)

    assert not ra.exists()


def test_ve_bieu_do_bao_loi_thieu_cot_nganh(tmp_path, bang_gia_tong_hop: pd.DataFrame) -> None:
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: nganh"):
        ve_bieu_do(bang_gia_tong_hop.drop(columns="nganh"), tmp_path / "hinh")


def test_ve_bieu_do_bao_loi_khi_cot_gia_toan_gia_tri_thieu(
    tmp_path, bang_gia_tong_hop: pd.DataFrame,
) -> None:
    with pytest.raises(DuLieuError, match="gia_dong_cua toàn giá trị thiếu"):
        ve_bieu_do(bang_gia_tong_hop.assign(gia_dong_cua=np.nan), tmp_path / "hinh")


def test_bo_bieu_do_nhan_cac_bo_tinh_qua_ham_tao(
    tmp_path, bang_gia_tong_hop: pd.DataFrame,
) -> None:
    cau_hinh = CauHinh()
    bo = BoBieuDo(cau_hinh, BoPhanTich(cau_hinh), BoRuiRo(cau_hinh))

    assert len(bo.ve(bang_gia_tong_hop, tmp_path)) == 3


@pytest.mark.parametrize("khoa, gia_tri", [("figure_dpi", 100), ("figure_minimum_years", 0)])
def test_bo_bieu_do_bao_loi_khi_cau_hinh_sai(khoa: str, gia_tri: int) -> None:
    cau_hinh = CauHinh()
    cau_hinh.phan_tich[khoa] = gia_tri

    with pytest.raises(DuLieuError, match=khoa):
        BoBieuDo(cau_hinh, BoPhanTich(cau_hinh), BoRuiRo(cau_hinh))


def test_hinh_la_lop_truu_tuong(bang_dong_gop: pd.DataFrame) -> None:
    with pytest.raises(TypeError):
        Hinh(bang_dong_gop)


def test_hinh_bao_loi_dpi_duoi_150(bang_dong_gop: pd.DataFrame) -> None:
    with pytest.raises(DuLieuError, match="dpi"):
        HinhDongGopPhuongSai(bang_dong_gop, dpi=96)


def test_hinh_1_hai_panel_rieng_co_nhan_don_vi_va_chu_giai(
    bang_nganh_san: pd.DataFrame,
) -> None:
    hinh = HinhLoiSuatBienDong(bang_nganh_san, so_nam_toi_thieu=3).dung()

    assert len(hinh.axes) == 2  # Hai panel, không có trục tung thứ hai.
    assert all("%/năm" in ax.get_ylabel() for ax in hinh.axes)
    assert all(ax.get_legend() is not None for ax in hinh.axes)
    assert hinh.axes[1].get_xlabel()


def test_hinh_1_chi_ve_nhom_du_so_nam_toi_thieu(bang_nganh_san: pd.DataFrame) -> None:
    du = HinhLoiSuatBienDong(bang_nganh_san, so_nam_toi_thieu=3)
    thap = HinhLoiSuatBienDong(bang_nganh_san, so_nam_toi_thieu=1)

    assert set(du.tong_hop_nhom("trung_vi_loi_suat_pct").index) == {
        ("X", "HOSE"), ("X", "HNX"), ("Y", "HOSE"),
    }
    assert ("Y", "HNX") in thap.tong_hop_nhom("trung_vi_loi_suat_pct").index
    assert thap.tong_hop_nhom("trung_vi_loi_suat_pct").loc[("Y", "HNX"), "so_nam"] == 1


def test_hinh_1_tinh_trung_vi_va_khoang_qua_cac_nam(bang_nganh_san: pd.DataFrame) -> None:
    gop = HinhLoiSuatBienDong(bang_nganh_san).tong_hop_nhom("trung_vi_loi_suat_pct")

    dong = gop.loc[("X", "HOSE")]  # 10 + nam % 5 với nam = 2023, 2024, 2025 là 13, 14, 10.
    assert (dong["giua"], dong["thap"], dong["cao"]) == (13.0, 10.0, 14.0)


def test_hinh_2_truc_tung_bat_dau_tu_0_va_co_nhan_chu_giai(
    bang_phan_hoa: pd.DataFrame,
) -> None:
    hinh = HinhPhanHoa(bang_phan_hoa).dung()
    ax = hinh.axes[0]

    assert len(hinh.axes) == 1
    assert ax.get_ylim()[0] == 0
    assert "điểm phần trăm" in ax.get_ylabel()
    assert [t.get_text() for t in ax.get_legend().get_texts()] == [
        "Giữa hai sàn, trong cùng ngành", "Giữa các cặp ngành, trong cùng sàn",
    ]
    assert "n=3" in [t.get_text() for t in ax.get_xticklabels()][0]


def test_hinh_3_giu_dong_gop_am_va_xep_giam_dan(bang_dong_gop: pd.DataFrame) -> None:
    ax = HinhDongGopPhuongSai(bang_dong_gop).dung().axes[0]

    chieu_rong = [thanh.get_width() for thanh in ax.patches]
    nhan_nganh = [t.get_text() for t in ax.get_yticklabels()]
    assert min(chieu_rong) == pytest.approx(-5.0)
    assert nhan_nganh == ["Z", "Y", "X"]  # Trục y đi từ dưới lên: ngành đứng đầu ở trên cùng.
    assert "Đóng góp âm (%)" in [t.get_text() for t in ax.get_legend().get_texts()]


def test_hinh_3_khong_hien_chu_giai_am_khi_khong_co_dong_gop_am(
    bang_dong_gop: pd.DataFrame,
) -> None:
    ax = HinhDongGopPhuongSai(bang_dong_gop.assign(dong_gop_pct=[60.0, 30.0, 10.0])).dung().axes[0]

    assert "Đóng góp âm (%)" not in [t.get_text() for t in ax.get_legend().get_texts()]


def test_hinh_3_van_ve_duoc_khi_dong_gop_khong_xac_dinh(
    tmp_path, bang_dong_gop: pd.DataFrame,
) -> None:
    bang = bang_dong_gop.assign(dong_gop_pct=np.nan, trang_thai="phuong_sai_bang_0")

    tep = HinhDongGopPhuongSai(bang).luu(tmp_path)

    assert tep.exists() and tep.stat().st_size > 0


@pytest.mark.parametrize("lop_hinh, bo_cot", [
    (HinhLoiSuatBienDong, "bang_nganh_san"),
    (HinhPhanHoa, "bang_phan_hoa"),
    (HinhDongGopPhuongSai, "bang_dong_gop"),
])
def test_hinh_bao_loi_bang_rong_hoac_thieu_cot(lop_hinh, bo_cot: str, request) -> None:
    bang = request.getfixturevalue(bo_cot)

    with pytest.raises(DuLieuError, match="rỗng"):
        lop_hinh(bang.iloc[:0])
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc"):
        lop_hinh(bang.drop(columns=bang.columns[0]))