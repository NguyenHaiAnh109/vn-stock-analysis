"""Kiểm thử ba hình kết quả: dữ liệu vào, nhãn, độ phân giải và nơi ghi tệp."""

import struct

import numpy as np
import pandas as pd
import pytest
from matplotlib.figure import Figure

from src.vn_stock_analysis.bieu_do import (
    BoBieuDo,
    ve_bieu_do,
    ve_hinh_1_nganh_san,
    ve_hinh_2_phan_hoa,
    ve_hinh_3_dong_gop_rui_ro,
    ve_tat_ca_bieu_do,
)
from src.vn_stock_analysis.cau_hinh import CauHinh
from src.vn_stock_analysis.lop_co_so import DuLieuError
from src.vn_stock_analysis.phan_tich import KHOA_NGANH_SAN_NAM, BoPhanTich

TEN_TEP = [
    "h1_loi_suat_bien_dong_nganh_san.png",
    "h2_phan_hoa_theo_nam.png",
    "h3_dong_gop_phuong_sai_nganh.png",
]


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
    """Hai ngành × hai sàn × ba năm, có hai dòng thiếu cho (Y, HNX)."""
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
    """Bảng giá sạch nhỏ: 4 nhóm ngành-sàn × 8 mã, 126 phiên của năm 2024."""
    rng = np.random.default_rng(20262)
    ngay = pd.bdate_range("2024-01-02", periods=126)
    cac_bang = []
    for san in ("HOSE", "HNX"):
        for nganh in ("X", "Y"):
            for i in range(8):
                gia = 100 * np.cumprod(1 + rng.normal(0, 0.02, len(ngay)))
                cac_bang.append(pd.DataFrame({
                    "ma": f"{san}_{nganh}_{i}", "ngay": ngay, "phien": range(len(ngay)),
                    "san": san, "nganh": nganh, "gia_dong_cua_dieu_chinh": gia,
                }))
    return pd.concat(cac_bang, ignore_index=True)


@pytest.mark.parametrize("dpi_cau_hinh", [None, 240])
def test_ve_bieu_do_ghi_ba_png_dung_thu_muc_va_dung_dpi(
    tmp_path, monkeypatch, bang_gia_tong_hop: pd.DataFrame, dpi_cau_hinh,
) -> None:
    """Kiểm tra nơi ghi, DPI theo cấu hình và bảo toàn bảng đầu vào."""
    truoc = bang_gia_tong_hop.copy(deep=True)
    ra = tmp_path / "ket_qua" / "hinh"
    ghi_anh = Figure.savefig
    vi_tri_anh_tam = []

    def theo_doi_ghi_anh(fig, duong_dan, *args, **kwargs):
        vi_tri_anh_tam.append(duong_dan)
        return ghi_anh(fig, duong_dan, *args, **kwargs)

    monkeypatch.setattr(Figure, "savefig", theo_doi_ghi_anh)

    cau_hinh = CauHinh()
    if dpi_cau_hinh is None:
        dpi_mong_doi = cau_hinh.phan_tich["figure_dpi"]
        duong_dan = ve_bieu_do(bang_gia_tong_hop, ra)
    else:
        cau_hinh.phan_tich["figure_dpi"] = dpi_cau_hinh
        dpi_mong_doi = dpi_cau_hinh
        duong_dan = BoBieuDo(cau_hinh).ve(bang_gia_tong_hop, ra)

    assert [p.name for p in duong_dan] == TEN_TEP
    assert all(p.parent == ra for p in duong_dan)
    assert {p.name for p in ra.iterdir()} == set(TEN_TEP)
    assert [p.name for p in ra.parent.iterdir()] == ["hinh"]
    assert len(vi_tri_anh_tam) == 3
    assert all(p.is_relative_to(ra) for p in vi_tri_anh_tam)
    for tep in duong_dan:
        rong, cao, dpi = doc_png(tep)
        assert dpi == pytest.approx(dpi_mong_doi, abs=0.5)
        assert rong > 1000 and cao > 600
    pd.testing.assert_frame_equal(bang_gia_tong_hop, truoc)


def test_ve_bieu_do_chay_lai_cho_cung_ten_tep_va_kich_thuoc(
    tmp_path, bang_gia_tong_hop: pd.DataFrame,
) -> None:
    """Kiểm tra tên tệp và kích thước ảnh nhất quán giữa hai lần vẽ."""
    lan_mot = ve_bieu_do(bang_gia_tong_hop, tmp_path / "a")
    lan_hai = ve_bieu_do(bang_gia_tong_hop, tmp_path / "b")

    assert [p.name for p in lan_mot] == [p.name for p in lan_hai]
    assert [doc_png(p)[:2] for p in lan_mot] == [doc_png(p)[:2] for p in lan_hai]


@pytest.mark.parametrize("cat_dau_nam", [True, False])
def test_ve_bieu_do_dung_lich_goc_khi_bang_gia_bi_cat(
    tmp_path, monkeypatch, bang_gia_tong_hop: pd.DataFrame, cat_dau_nam: bool,
) -> None:
    """Bảng đưa vào Hình 1 và Hình 2 dùng đúng lịch gốc khi mẫu mất phiên biên."""
    lich = pd.DatetimeIndex(bang_gia_tong_hop["ngay"].unique()).sort_values()
    phien_bi_cat = lich[:5] if cat_dau_nam else lich[-5:]
    bang_cat = bang_gia_tong_hop.loc[~bang_gia_tong_hop["ngay"].isin(phien_bi_cat)]

    cau_hinh = CauHinh()
    bo_phan_tich = BoPhanTich(cau_hinh, lich_phien=lich)
    b1_mong_doi = bo_phan_tich.tong_hop(bang_cat, KHOA_NGANH_SAN_NAM)
    b2_mong_doi = bo_phan_tich.phan_hoa(bang_cat)
    assert b1_mong_doi["trung_vi_loi_suat_pct"].isna().all()
    assert b1_mong_doi["trung_vi_bien_dong_pct"].notna().all()

    cac_bang_da_ve = []

    def ghi_nhan(b1, b2, b3, thu_muc_ra, *, dpi):
        cac_bang_da_ve.append((b1, b2))
        return {"hinh_1": thu_muc_ra / TEN_TEP[0]}

    monkeypatch.setattr("src.vn_stock_analysis.bieu_do.ve_tat_ca_bieu_do", ghi_nhan)
    BoBieuDo(cau_hinh).ve(bang_cat, tmp_path, lich_phien=lich)

    [(b1_thuc_te, b2_thuc_te)] = cac_bang_da_ve
    pd.testing.assert_frame_equal(b1_thuc_te, b1_mong_doi)
    pd.testing.assert_frame_equal(b2_thuc_te, b2_mong_doi)


def test_ve_bieu_do_bao_loi_bang_rong_va_khong_tao_thu_muc(
    tmp_path, bang_gia_tong_hop: pd.DataFrame,
) -> None:
    """Kiểm tra bảng giá rỗng gây lỗi trước khi tạo thư mục ảnh."""
    ra = tmp_path / "hinh"

    with pytest.raises(DuLieuError, match="Bảng giá rỗng"):
        ve_bieu_do(bang_gia_tong_hop.iloc[:0], ra)

    assert not ra.exists()


def test_ve_bieu_do_bao_loi_thieu_cot_nganh(tmp_path, bang_gia_tong_hop: pd.DataFrame) -> None:
    """Kiểm tra lỗi DuLieuError khi bảng giá thiếu cột ngành."""
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: nganh"):
        ve_bieu_do(bang_gia_tong_hop.drop(columns="nganh"), tmp_path / "hinh")


def test_ve_bieu_do_bao_loi_khi_cot_gia_toan_gia_tri_thieu(
    tmp_path, bang_gia_tong_hop: pd.DataFrame,
) -> None:
    """Kiểm tra lỗi DuLieuError khi cột giá điều chỉnh chỉ chứa giá trị thiếu."""
    with pytest.raises(DuLieuError, match="gia_dong_cua_dieu_chinh toàn giá trị thiếu"):
        ve_bieu_do(bang_gia_tong_hop.assign(gia_dong_cua_dieu_chinh=np.nan), tmp_path / "hinh")


@pytest.fixture
def hinh_da_ve(monkeypatch) -> list[Figure]:
    """Giữ Figure để kiểm tra nội dung của biểu đồ."""
    cac_hinh = []

    def ghi_nhan(fig, *args, **kwargs):
        cac_hinh.append(fig)

    monkeypatch.setattr(Figure, "savefig", ghi_nhan)
    return cac_hinh


def test_hinh_1_hai_khung_co_don_vi_chu_giai_va_trung_vi(
    tmp_path, bang_nganh_san, hinh_da_ve,
) -> None:
    """Kiểm tra hai khung Hình 1 có đơn vị, chú giải sàn và giá trị trung vị qua các năm."""
    ve_hinh_1_nganh_san(bang_nganh_san, tmp_path / "h1.png")
    trai, phai = hinh_da_ve[0].axes

    assert all("(%)" in ax.get_xlabel() for ax in (trai, phai))
    assert [t.get_text() for t in phai.get_legend().get_texts()] == ["HOSE", "HNX"]
    assert "13.0%" in [t.get_text() for t in trai.texts]  # Trung vị của 13, 14, 10.


def test_hinh_2_phan_biet_thieu_du_lieu_voi_gia_tri_0(
    tmp_path, bang_phan_hoa, hinh_da_ve,
) -> None:
    """Kiểm tra Hình 2 ghi số ngành chung và hiển thị riêng giá trị 0 với dữ liệu thiếu."""
    bang_phan_hoa.loc[0, "giua_san_diem_pct"] = 0.0
    ve_hinh_2_phan_hoa(bang_phan_hoa, tmp_path / "h2.png")
    ax = hinh_da_ve[0].axes[0]

    assert ax.get_ylim()[0] == 0
    assert len(ax.patches) == 4
    assert len(ax.collections[0].get_offsets()) == 2
    assert "Thiếu dữ liệu" in [t.get_text() for t in ax.get_legend().get_texts()]
    assert "0.00" in [t.get_text() for t in ax.texts]
    assert "n=1" in ax.get_xticklabels()[-1].get_text()


@pytest.mark.parametrize("dong_gop", [[80.0, 25.0, -5.0], [60.0, 30.0, 10.0]])
def test_hinh_3_xep_giam_dan_va_chu_giai_dong_gop_am(
    tmp_path, bang_dong_gop, hinh_da_ve, dong_gop,
) -> None:
    """Kiểm tra thứ tự các ngành và chú giải của Hình 3 khi có hoặc không có đóng góp âm."""
    bang_dong_gop["dong_gop_pct"] = dong_gop
    ve_hinh_3_dong_gop_rui_ro(bang_dong_gop, tmp_path / "h3.png")
    ax = hinh_da_ve[0].axes[0]

    assert [thanh.get_width() for thanh in ax.patches] == pytest.approx(dong_gop[::-1])
    assert [t.get_text() for t in ax.get_yticklabels()] == ["Z", "Y", "X"]
    chu_giai = [t.get_text() for t in ax.get_legend().get_texts()]
    assert ("Ngành đóng góp âm (giảm phương sai)" in chu_giai) == (min(dong_gop) < 0)


@pytest.mark.parametrize(("trang_thai", "thong_bao"), [
    ("phuong_sai_bang_0", "Phương sai danh mục bằng 0"),
    ("phuong_sai_khong_vuot_nguong", "không vượt ngưỡng cấu hình"),
])
def test_hinh_3_hien_thong_bao_khi_khong_co_ty_le(
    tmp_path, bang_dong_gop, hinh_da_ve, trang_thai, thong_bao,
) -> None:
    """Kiểm tra Hình 3 phân biệt phương sai bằng 0 và dương dưới ngưỡng."""
    bang = bang_dong_gop.assign(dong_gop_pct=np.nan, trang_thai=trang_thai)
    ve_hinh_3_dong_gop_rui_ro(bang, tmp_path / "h3.png")
    ax = hinh_da_ve[0].axes[0]

    assert not ax.patches
    assert thong_bao in ax.texts[0].get_text()


def test_ve_tat_ca_van_xuat_ba_png_khi_phuong_sai_bang_0(
    tmp_path, bang_nganh_san, bang_phan_hoa, bang_dong_gop,
) -> None:
    """Kiểm tra vẫn xuất đủ ba PNG khi phương sai danh mục bằng 0."""
    b3 = bang_dong_gop.assign(dong_gop_pct=np.nan, trang_thai="phuong_sai_bang_0")
    ket_qua = ve_tat_ca_bieu_do(bang_nganh_san, bang_phan_hoa, b3, tmp_path / "hinh")

    assert list(ket_qua) == ["hinh_1", "hinh_2", "hinh_3"]
    assert [tep.name for tep in ket_qua.values()] == TEN_TEP
    assert all(doc_png(tep)[0] > 0 for tep in ket_qua.values())


def test_ve_tat_ca_giu_bo_anh_cu_khi_b3_rong(
    tmp_path, bang_nganh_san, bang_phan_hoa, bang_dong_gop,
) -> None:
    """Kiểm tra ảnh có sẵn giữ nguyên nếu B3 rỗng làm lần vẽ mới thất bại."""
    for ten in TEN_TEP:
        (tmp_path / ten).write_bytes(b"previous")

    with pytest.raises(DuLieuError, match="Bảng B3 rỗng"):
        ve_tat_ca_bieu_do(bang_nganh_san, bang_phan_hoa, bang_dong_gop.iloc[:0], tmp_path)

    assert {tep.name: tep.read_bytes() for tep in tmp_path.iterdir()} == dict.fromkeys(TEN_TEP, b"previous")


@pytest.mark.parametrize("ham_ve, bo_cot", [
    (ve_hinh_1_nganh_san, "bang_nganh_san"),
    (ve_hinh_2_phan_hoa, "bang_phan_hoa"),
    (ve_hinh_3_dong_gop_rui_ro, "bang_dong_gop"),
])
def test_hinh_bao_loi_bang_rong_hoac_thieu_cot(ham_ve, bo_cot, request, tmp_path) -> None:
    """Kiểm tra từng hàm vẽ báo lỗi DuLieuError khi bảng rỗng hoặc thiếu cột bắt buộc."""
    bang = request.getfixturevalue(bo_cot)
    tep = tmp_path / "hinh.png"

    with pytest.raises(DuLieuError, match="rỗng"):
        ham_ve(bang.iloc[:0], tep)
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc"):
        ham_ve(bang.drop(columns=bang.columns[0]), tep)
    assert not tep.exists()
