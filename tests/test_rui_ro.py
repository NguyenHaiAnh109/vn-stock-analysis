"""Kiểm thử đóng góp phương sai theo ngành bằng bảng giá nhỏ tạo trong bộ nhớ."""

import json

import numpy as np
import pandas as pd
import pytest

from src.vn_stock_analysis.cau_hinh import CauHinh
from src.vn_stock_analysis.lop_co_so import DuLieuError
from src.vn_stock_analysis.phan_tich import BoRuiRo

LOI_SUAT_A = [0.04, -0.04, 0.04, -0.04]
LOI_SUAT_B = [-0.01, 0.01, -0.01, 0.01]


def tao_bo(so_ma: int = 2, so_phien: int = 2, **khac) -> BoRuiRo:
    """Tạo bộ tính với ngưỡng nhỏ để dùng được bảng giá vài mã, vài phiên."""
    cau_hinh = CauHinh()
    cau_hinh.phan_tich["minimum_portfolio_symbols"] = so_ma
    cau_hinh.phan_tich["minimum_daily_returns"] = so_phien
    cau_hinh.phan_tich.update(khac)
    return BoRuiRo(cau_hinh)


def tao_bang_gia(ma: str, nganh: str | None, loi_suat: list[float], phien_dau: int = 0):
    """Dựng chuỗi giá bắt đầu từ 100 sao cho lợi suất từng phiên đúng bằng loi_suat."""
    gia = 100 * np.concatenate([[1.0], np.cumprod(1 + np.array(loi_suat))])
    phien = np.arange(phien_dau, phien_dau + len(gia))
    return pd.DataFrame({
        "ma": ma,
        "nganh": nganh,
        "phien": phien,
        "ngay": pd.Timestamp("2024-01-02") + pd.to_timedelta(phien, unit="D"),
        "gia_dong_cua_dieu_chinh": gia,
    })


@pytest.fixture
def bang_hai_nganh() -> pd.DataFrame:
    """Hai mã, mỗi mã một ngành, lợi suất ngược dấu và biên độ khác nhau."""
    return pd.concat([
        tao_bang_gia("A", "X", LOI_SUAT_A),
        tao_bang_gia("B", "Y", LOI_SUAT_B),
    ], ignore_index=True)


def test_tinh_khop_dap_so_tinh_tay_va_giu_dong_gop_am(bang_hai_nganh: pd.DataFrame) -> None:
    """Đối chiếu tỷ lệ đóng góp và thứ hạng với đáp số tính tay, kể cả đóng góp âm."""
    # Lợi suất danh mục = ±0,015; phần ngành X = ±0,02; phần ngành Y = ∓0,005.
    # Đóng góp X = 4 * 0,02 * 0,015 / (4 * 0,015^2) = 4/3; Y = -1/3.
    ket_qua = tao_bo(so_phien=4).tinh(bang_hai_nganh).set_index("nganh")

    assert ket_qua.loc["X", "dong_gop_pct"] == pytest.approx(400 / 3)
    assert ket_qua.loc["Y", "dong_gop_pct"] == pytest.approx(-100 / 3)
    assert ket_qua.loc["X", "ty_trong_binh_quan_pct"] == pytest.approx(50)
    assert ket_qua.loc["X", "hang"] == 1
    assert ket_qua.loc["Y", "hang"] == 2
    assert ket_qua["trang_thai"].eq("hop_le").all()


def test_tinh_tong_dong_gop_bang_100_phan_tram() -> None:
    """Kiểm tra tổng đóng góp bằng 100% và phát hiện khi tổng lệch khỏi 100%."""
    rng = np.random.default_rng(20262)
    nganh = {"A": "X", "B": "X", "C": "Y", "D": "Z", "E": "Z"}
    bang = pd.concat([
        tao_bang_gia(ma, ten, list(rng.normal(0, 0.02, 80))) for ma, ten in nganh.items()
    ], ignore_index=True)

    ket_qua = tao_bo(so_phien=80).tinh(bang)

    assert ket_qua["dong_gop_pct"].sum() == pytest.approx(100)
    assert BoRuiRo.kiem_tra_tong(ket_qua)
    assert not BoRuiRo.kiem_tra_tong(ket_qua.assign(dong_gop_pct=ket_qua["dong_gop_pct"] + 1))


@pytest.mark.parametrize("bang_cu", [False, True], ids=["san-theo-lich-su", "co-nguon-san-cu"])
def test_tinh_b3_chi_dung_cap_phien_hose_hnx_da_xac_minh(bang_hai_nganh, bang_cu: bool) -> None:
    """Kiểm tra B3 loại phiên chưa xác minh, mã UPCOM và khoảng trống trên lịch chung."""
    gia = bang_hai_nganh.assign(san="HOSE")
    gia.loc[gia["ma"].eq("B"), "san"] = "HNX"
    ngoai_san = tao_bang_gia("C", "Z", LOI_SUAT_A).assign(san="UPCOM")
    bo_phien = gia["phien"].eq(2)
    if bang_cu:
        gia["nguon_san"] = "lich_su_niem_yet"
        gia.loc[bo_phien, "nguon_san"] = "ho_so_hien_tai"
        ngoai_san["nguon_san"] = "lich_su_niem_yet"
    else:
        gia.loc[bo_phien, "san"] = pd.NA
    bo = tao_bo()
    mong_doi = bo.tinh(gia.loc[~bo_phien])

    ket_qua = bo.tinh_theo_san_xac_minh(pd.concat([gia, ngoai_san]))

    pd.testing.assert_frame_equal(ket_qua, mong_doi)
    assert ket_qua.attrs["so_phien"] == 2


def test_tinh_khop_cong_thuc_doc_lap_khi_so_ma_doi_theo_phien() -> None:
    """Đối chiếu tỷ trọng và đóng góp với phép tính độc lập khi số mã thay đổi theo phiên."""
    # Mã C chỉ có lợi suất ở phiên 3 và 4, nên danh mục có 2 mã rồi 3 mã.
    a = [0.02, -0.01, 0.03, -0.02]
    b = [-0.01, 0.02, 0.01, 0.02]
    c = [0.01, -0.02]
    bang = pd.concat([
        tao_bang_gia("A", "X", a),
        tao_bang_gia("B", "Y", b),
        tao_bang_gia("C", "X", c, phien_dau=2),
    ], ignore_index=True)
    so_ma = np.array([2, 2, 3, 3])
    phan_x = (np.array(a) + np.array([0, 0, *c])) / so_ma
    phan_y = np.array(b) / so_ma
    danh_muc = phan_x + phan_y
    mong_doi = {
        "X": np.cov(phan_x, danh_muc)[0, 1] / danh_muc.var(ddof=1) * 100,
        "Y": np.cov(phan_y, danh_muc)[0, 1] / danh_muc.var(ddof=1) * 100,
    }
    trong_so_x = np.mean(np.array([1, 1, 2, 2]) / so_ma) * 100

    ket_qua = tao_bo(so_phien=4).tinh(bang).set_index("nganh")

    assert ket_qua.attrs["so_phien"] == 4
    assert ket_qua.loc["X", "so_ma"] == 2
    assert ket_qua.loc["X", "dong_gop_pct"] == pytest.approx(mong_doi["X"])
    assert ket_qua.loc["Y", "dong_gop_pct"] == pytest.approx(mong_doi["Y"])
    assert ket_qua.loc["X", "ty_trong_binh_quan_pct"] == pytest.approx(trong_so_x)
    assert ket_qua["dong_gop_pct"].sum() == pytest.approx(100)


def test_tinh_chi_dung_phien_du_so_ma_toi_thieu_cho_moi_nganh() -> None:
    """Kiểm tra mọi ngành dùng cùng tập phiên có đủ số mã tối thiểu."""
    bang = pd.concat([
        tao_bang_gia("A", "X", [0.02, -0.01, 0.03, -0.02]),
        tao_bang_gia("B", "Y", [-0.01, 0.02, 0.01, 0.02]),
        tao_bang_gia("C", "X", [0.01, -0.02], phien_dau=2),
    ], ignore_index=True)

    ket_qua = tao_bo(so_ma=3, so_phien=2).tinh(bang).set_index("nganh")

    assert ket_qua.attrs["so_phien"] == 2
    assert ket_qua.attrs["so_phien_bi_loai_thieu_ma"] == 2
    assert ket_qua.loc["X", "ty_trong_binh_quan_pct"] == pytest.approx(200 / 3)
    assert ket_qua.loc["Y", "ty_trong_binh_quan_pct"] == pytest.approx(100 / 3)


def test_tinh_bo_nganh_khong_co_ma_trong_phien_du_dieu_kien() -> None:
    """Ngành chỉ có lợi suất trong phiên bị loại sẽ không có mặt trong B3."""
    bang = pd.concat([
        tao_bang_gia("A", "X", LOI_SUAT_A),
        tao_bang_gia("B", "Y", LOI_SUAT_B),
        tao_bang_gia("C", "Z", [0.01], phien_dau=4),
    ], ignore_index=True)

    bo = tao_bo(so_phien=4)
    ket_qua = bo.tinh(bang)

    assert set(ket_qua["nganh"]) == {"X", "Y"}
    assert ket_qua.attrs["so_phien_bi_loai_thieu_ma"] == 1
    assert ket_qua.attrs["so_ma_danh_muc"] == 2
    assert bo.kiem_tra_tong(ket_qua)


@pytest.mark.parametrize(("bien_do", "trang_thai", "dien_giai"), [
    (0.0, "phuong_sai_bang_0", "bằng 0"),
    (1e-7, "phuong_sai_khong_vuot_nguong", "không vượt ngưỡng"),
])
def test_tinh_phuong_sai_khong_vuot_nguong(bien_do, trang_thai, dien_giai) -> None:
    """Phân biệt hai trạng thái và ghi tóm tắt thành JSON chuẩn."""
    bang = pd.concat([
        tao_bang_gia("A", "X", [bien_do, -bien_do, bien_do, -bien_do]),
        tao_bang_gia("B", "Y", [0.0] * 4),
    ], ignore_index=True)

    ket_qua = tao_bo(so_phien=4).tinh(bang)

    assert ket_qua["dong_gop_pct"].isna().all()
    assert ket_qua["trang_thai"].eq(trang_thai).all()
    assert not BoRuiRo.kiem_tra_tong(ket_qua)
    assert dien_giai in BoRuiRo.ket_luan(ket_qua)
    tom_tat = json.loads(json.dumps(BoRuiRo.tom_tat(ket_qua), allow_nan=False))
    assert tom_tat["tong_dong_gop_pct"] is None
    assert "nganh_dong_gop_cao_nhat" not in tom_tat


def test_tinh_bo_cap_loi_suat_khong_lien_tiep(bang_hai_nganh: pd.DataFrame) -> None:
    """Kiểm tra phép tính lợi suất bỏ qua cặp phiên bị ngắt quãng."""
    thieu = bang_hai_nganh["ma"].eq("A") & bang_hai_nganh["phien"].eq(2)
    bang = bang_hai_nganh.loc[~thieu]

    ket_qua = tao_bo(so_ma=2, so_phien=2).tinh(bang)

    # A thiếu giá ở phiên 2 và không thể nối từ phiên 1 sang 3.
    # Chỉ phiên 1 và 4 có lợi suất của cả hai mã.
    assert ket_qua.attrs["so_phien"] == 2
    assert ket_qua.attrs["so_phien_bi_loai_thieu_ma"] == 2


def test_tinh_ma_thieu_nganh_vao_nhom_chua_phan_nganh() -> None:
    """Kiểm tra mã thiếu ngành được gộp vào UNCLASSIFIED và vẫn được tính vào tổng."""
    bang = pd.concat([
        tao_bang_gia("A", "X", LOI_SUAT_A),
        tao_bang_gia("B", None, LOI_SUAT_B),
    ], ignore_index=True)

    ket_qua = tao_bo(so_phien=4).tinh(bang).set_index("nganh")

    assert set(ket_qua.index) == {"X", "UNCLASSIFIED"}
    assert ket_qua["dong_gop_pct"].sum() == pytest.approx(100)


def test_tinh_khong_sua_bang_dau_vao_va_ket_qua_lap_lai(bang_hai_nganh: pd.DataFrame) -> None:
    """Kiểm tra hai lần tính cho cùng kết quả và giữ nguyên bảng đầu vào."""
    truoc = bang_hai_nganh.copy(deep=True)
    bo = tao_bo(so_phien=4)

    lan_mot = bo.tinh(bang_hai_nganh)
    lan_hai = bo.tinh(bang_hai_nganh)

    pd.testing.assert_frame_equal(bang_hai_nganh, truoc)
    pd.testing.assert_frame_equal(lan_mot, lan_hai)


def test_ket_luan_neu_nganh_dau_ty_le_ty_trong_va_dong_gop_am(
    bang_hai_nganh: pd.DataFrame,
) -> None:
    """Kiểm tra câu kết luận có ngành đứng đầu, tỷ lệ, tỷ trọng và đóng góp âm."""
    ket_qua = tao_bo(so_phien=4).tinh(bang_hai_nganh)

    cau = BoRuiRo.ket_luan(ket_qua)

    assert "Ngành X đứng đầu" in cau
    assert "133.3%" in cau
    assert "tỷ trọng bình quân 50.0%" in cau
    assert "Y (-33.3%)" in cau


def test_tom_tat_co_du_khoa_de_ghi_json(bang_hai_nganh: pd.DataFrame) -> None:
    """Kiểm tra số liệu tóm tắt dùng để ghi JSON khớp kết quả của danh mục mẫu."""
    ket_qua = BoRuiRo.tom_tat(tao_bo(so_phien=4).tinh(bang_hai_nganh))

    assert ket_qua["nganh_dong_gop_cao_nhat"] == "X"
    assert ket_qua["dong_gop_cao_nhat_pct"] == pytest.approx(400 / 3)
    assert ket_qua["so_nganh_dong_gop_am"] == 1
    assert ket_qua["so_phien_danh_muc"] == 4
    assert ket_qua["tong_dong_gop_pct"] == pytest.approx(100)


def test_tinh_bao_loi_bang_rong(bang_hai_nganh: pd.DataFrame) -> None:
    """Kiểm tra bảng giá rỗng gây lỗi DuLieuError."""
    with pytest.raises(DuLieuError, match="Bảng giá rỗng"):
        tao_bo().tinh(bang_hai_nganh.iloc[:0])


def test_tinh_bao_loi_thieu_cot(bang_hai_nganh: pd.DataFrame) -> None:
    """Kiểm tra lỗi DuLieuError khi bảng giá thiếu cột ngành."""
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: nganh"):
        tao_bo().tinh(bang_hai_nganh.drop(columns="nganh"))


@pytest.mark.parametrize("ten_ham", ["tinh", "tinh_theo_san_xac_minh"])
def test_tinh_bao_loi_thieu_cot_phien(bang_hai_nganh: pd.DataFrame, ten_ham: str) -> None:
    """Hai đường tính B3 đều yêu cầu số phiên trên lịch chung."""
    bang = bang_hai_nganh.drop(columns="phien").assign(san="HOSE")
    with pytest.raises(DuLieuError, match="Thiếu cột bắt buộc: phien"):
        getattr(tao_bo(), ten_ham)(bang)


@pytest.mark.parametrize(
    ("tat_ca_ma", "phien_moi"),
    [(False, 9), (True, 1), (True, 9)],
    ids=["cung-ngay-khac-phien", "khac-ngay-cung-phien", "phien-giam-theo-ngay"],
)
def test_tinh_bao_loi_lich_phien_khong_nhat_quan(
    bang_hai_nganh: pd.DataFrame, tat_ca_ma: bool, phien_moi: int,
) -> None:
    """Lịch chung có đúng một số phiên mỗi ngày và phải tăng theo ngày."""
    dong = bang_hai_nganh["phien"].eq(2)
    if not tat_ca_ma:
        dong &= bang_hai_nganh["ma"].eq("A")
    bang = bang_hai_nganh.copy()
    bang.loc[dong, "phien"] = phien_moi

    with pytest.raises(DuLieuError, match="Cột phien phải tăng theo ngày"):
        tao_bo().tinh(bang)


def test_tinh_bao_loi_khi_toan_bo_gia_bi_thieu(bang_hai_nganh: pd.DataFrame) -> None:
    """Kiểm tra lỗi DuLieuError khi toàn bộ giá điều chỉnh bị thiếu."""
    with pytest.raises(DuLieuError, match="gia_dong_cua_dieu_chinh toàn giá trị thiếu"):
        tao_bo().tinh(bang_hai_nganh.assign(gia_dong_cua_dieu_chinh=np.nan))


def test_tinh_bao_loi_khoa_ma_ngay_trung(bang_hai_nganh: pd.DataFrame) -> None:
    """Kiểm tra lỗi DuLieuError khi một mã có nhiều dòng cho cùng ngày."""
    bang = pd.concat([bang_hai_nganh, bang_hai_nganh.iloc[:1]], ignore_index=True)

    with pytest.raises(DuLieuError, match="duy nhất"):
        tao_bo().tinh(bang)


def test_tinh_bao_loi_khi_khong_du_phien(bang_hai_nganh: pd.DataFrame) -> None:
    """Kiểm tra lỗi DuLieuError khi số phiên đủ mẫu thấp hơn ngưỡng cấu hình."""
    with pytest.raises(DuLieuError, match="cần tối thiểu 50 phiên"):
        tao_bo(so_phien=50).tinh(bang_hai_nganh)


@pytest.mark.parametrize(
    "khoa, gia_tri",
    [("minimum_portfolio_symbols", 1), ("minimum_daily_returns", "120"),
     ("variance_tolerance", -1.0)],
)
def test_khoi_tao_bao_loi_khi_nguong_cau_hinh_sai(khoa: str, gia_tri: object) -> None:
    """Kiểm tra các ngưỡng cấu hình sai kiểu hoặc ngoài phạm vi gây lỗi DuLieuError."""
    with pytest.raises(DuLieuError, match=khoa):
        tao_bo(**{khoa: gia_tri})
