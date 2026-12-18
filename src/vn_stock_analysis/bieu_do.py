"""Vẽ ba biểu đồ tổng hợp kết quả phân tích HOSE-HNX (2016-2025)."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from matplotlib import rcParams
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from .cau_hinh import CauHinh
from .lop_co_so import DuLieuError, kiem_tra_cot, thay_tep_tu_ban_tam
from .phan_tich import KHOA_NGANH_SAN_NAM, BoPhanTich, BoRuiRo

COT_B1 = {"nganh", "san", "nam", "trung_vi_loi_suat_pct", "trung_vi_bien_dong_pct"}
COT_B2 = {"nam", "so_nganh_chung", "giua_san_diem_pct", "giua_nganh_diem_pct", "trang_thai"}
COT_B3 = {"nganh", "ty_trong_binh_quan_pct", "dong_gop_pct"}

MAU_HOSE = "#1f5a8a"
MAU_HNX = "#d96b27"
MAU_NGANH = "#2e7d32"
MAU_RUI_RO_CAO = "#c62828"
MAU_RUI_RO_THUONG = "#3b76a8"
MAU_RUI_RO_AM = "#2e7d32"


def _chuan_bi_duong_dan(duong_dan: str | Path) -> Path:
    """Tạo thư mục cha nếu cần và trả về đường dẫn tệp dưới dạng Path."""
    p = Path(duong_dan)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _tao_hinh(kich_thuoc: tuple[float, float]) -> Figure:
    """Tạo hình PNG với font tiếng Việt và bộ vẽ không cần giao diện."""
    rcParams["axes.unicode_minus"] = False
    rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "sans-serif"]
    fig = Figure(figsize=kich_thuoc)
    FigureCanvasAgg(fig)
    return fig


def _luu_hinh(fig: Figure, duong_dan: str | Path, dpi: int) -> Path:
    """Lưu hình theo DPI yêu cầu và trả về đường dẫn."""
    out = _chuan_bi_duong_dan(duong_dan)
    fig.savefig(out, dpi=dpi, bbox_inches="tight")
    return out


def ve_hinh_1_nganh_san(b1: pd.DataFrame, duong_dan: str | Path, *, dpi: int = 200) -> Path:
    """Vẽ Hình 1 để so sánh lợi suất và độ biến động năm theo ngành và sàn.

    Tham so:
        b1: Bảng theo ngành, sàn và năm, có trung vị hai chỉ tiêu tính bằng phần trăm.
        duong_dan: Đường dẫn tệp ảnh cần ghi.
        dpi: Độ phân giải của ảnh, tính bằng điểm trên inch.
    Tra ve:
        Đường dẫn ảnh gồm hai khung, mỗi khung lấy trung vị qua các năm có số liệu.
    Ngoai le:
        DuLieuError: Bảng rỗng, thiếu cột bắt buộc hoặc thiếu dữ liệu ngành hợp lệ.
        OSError: Không thể tạo thư mục hoặc ghi tệp ảnh.
    """
    kiem_tra_cot(b1, COT_B1)
    if b1.empty:
        raise DuLieuError("Bảng B1 rỗng, không thể vẽ Hình 1")

    du_lieu = b1.copy()
    du_lieu["nganh"] = du_lieu["nganh"].astype(str).str.strip()
    du_lieu["san"] = du_lieu["san"].astype(str).str.strip().str.upper()

    tong_hop = (
        du_lieu.groupby(["nganh", "san"], as_index=False)
        .agg(
            loi_suat=("trung_vi_loi_suat_pct", "median"),
            bien_dong=("trung_vi_bien_dong_pct", "median"),
        )
    )
    tong_hop = tong_hop.dropna(subset=["loi_suat", "bien_dong"], how="all")
    cac_nganh = sorted(tong_hop["nganh"].unique())
    if not cac_nganh:
        raise DuLieuError("Không có dữ liệu ngành hợp lệ trong bảng B1")

    ls_pivot = tong_hop.pivot(index="nganh", columns="san", values="loi_suat").reindex(cac_nganh)
    bd_pivot = tong_hop.pivot(index="nganh", columns="san", values="bien_dong").reindex(cac_nganh)
    # Sắp xếp ngành theo trung bình độ biến động tăng dần từ dưới lên trên
    thu_tu = bd_pivot.mean(axis=1, skipna=True).sort_values(ascending=True).index.tolist()
    ls_pivot = ls_pivot.reindex(thu_tu)
    bd_pivot = bd_pivot.reindex(thu_tu)

    chieu_cao = max(5.5, 0.55 * len(thu_tu) + 1.8)
    fig = _tao_hinh((14, chieu_cao))
    ax1, ax2 = fig.subplots(1, 2, sharey=True)
    y = np.arange(len(thu_tu))
    h = 0.36

    for ax, bang, nhan_x, tieu_de_con in [
        (ax1, ls_pivot, "Trung vị lợi suất năm (%)", "A. Trung vị lợi suất năm theo ngành - sàn"),
        (
            ax2, bd_pivot, "Trung vị biến động năm (%)",
            "B. Trung vị độ biến động năm theo ngành - sàn",
        ),
    ]:
        gia_tri = bang.reindex(columns=["HOSE", "HNX"]).to_numpy(dtype=float, na_value=np.nan)
        hose_vals, hnx_vals = gia_tri.T

        bars_hose = ax.barh(
            y + h / 2, np.nan_to_num(hose_vals, nan=0.0), height=h, color=MAU_HOSE, label="HOSE",
        )
        bars_hnx = ax.barh(
            y - h / 2, np.nan_to_num(hnx_vals, nan=0.0), height=h, color=MAU_HNX, label="HNX",
        )

        for idx, (val_hose, val_hnx) in enumerate(zip(hose_vals, hnx_vals)):
            if np.isfinite(val_hose):
                offset = 0.8 if val_hose >= 0 else -0.8
                ha = "left" if val_hose >= 0 else "right"
                ax.text(
                    val_hose + offset, y[idx] + h / 2, f"{val_hose:.1f}%",
                    va="center", ha=ha, fontsize=8.5, color="#1a1a1a",
                )
            else:
                bars_hose[idx].set_alpha(0.0)
            if np.isfinite(val_hnx):
                offset = 0.8 if val_hnx >= 0 else -0.8
                ha = "left" if val_hnx >= 0 else "right"
                ax.text(
                    val_hnx + offset, y[idx] - h / 2, f"{val_hnx:.1f}%",
                    va="center", ha=ha, fontsize=8.5, color="#1a1a1a",
                )
            else:
                bars_hnx[idx].set_alpha(0.0)

        ax.axvline(0, color="#666666", linewidth=0.9, linestyle="--")
        ax.set_xlabel(nhan_x, fontsize=10, fontweight="bold")
        ax.set_title(tieu_de_con, fontsize=11, fontweight="bold", pad=10)
        ax.grid(axis="x", linestyle=":", alpha=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        vals_all = gia_tri[np.isfinite(gia_tri)]
        if len(vals_all) > 0:
            vmin, vmax = min(0.0, float(vals_all.min())), max(0.0, float(vals_all.max()))
            pad = max(5.0, (vmax - vmin) * 0.22)
            ax.set_xlim(vmin - (pad if vmin < 0 else 2.0), vmax + pad)

    ax1.set_yticks(y)
    ax1.set_yticklabels(thu_tu, fontsize=9.5, fontweight="bold")
    from matplotlib.patches import Patch
    ax2.legend(
        handles=[Patch(facecolor=MAU_HOSE, label="HOSE"), Patch(facecolor=MAU_HNX, label="HNX")],
        title="Sàn giao dịch",
        loc="lower right",
        frameon=True,
    )
    dau, cuoi = du_lieu["nam"].min(), du_lieu["nam"].max()
    giai_doan = str(dau) if dau == cuoi else f"{dau}-{cuoi}"
    fig.suptitle(
        f"Hình 1: So sánh lợi suất và độ biến động theo ngành - sàn ({giai_doan})",
        fontsize=13,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])

    return _luu_hinh(fig, duong_dan, dpi)


def ve_hinh_2_phan_hoa(b2: pd.DataFrame, duong_dan: str | Path, *, dpi: int = 200) -> Path:
    """Vẽ Hình 2 để so sánh hai thước đo phân hóa biến động qua các năm.

    Tham so:
        b2: Bảng theo năm, có số ngành chung và hai mức chênh lệch theo điểm phần trăm.
        duong_dan: Đường dẫn tệp ảnh cần ghi.
        dpi: Độ phân giải của ảnh, tính bằng điểm trên inch.
    Tra ve:
        Đường dẫn ảnh so sánh phân hóa giữa sàn và giữa ngành, có đánh dấu dữ liệu thiếu.
    Ngoai le:
        DuLieuError: Bảng rỗng hoặc thiếu cột bắt buộc.
        OSError: Không thể tạo thư mục hoặc ghi tệp ảnh.
    """
    kiem_tra_cot(b2, COT_B2)
    if b2.empty:
        raise DuLieuError("Bảng B2 rỗng, không thể vẽ Hình 2")

    du_lieu = b2.sort_values("nam").reset_index(drop=True)
    nam = du_lieu["nam"].to_numpy()
    giua_san = pd.to_numeric(du_lieu["giua_san_diem_pct"], errors="coerce").to_numpy(
        dtype=float, na_value=np.nan,
    )
    giua_nganh = pd.to_numeric(du_lieu["giua_nganh_diem_pct"], errors="coerce").to_numpy(
        dtype=float, na_value=np.nan,
    )

    fig = _tao_hinh((11.5, 5.8))
    ax = fig.subplots()
    x = np.arange(len(nam))
    w = 0.36

    vi_tri_thieu = []
    for vi_tri, gia_tri, mau, nhan in (
        (x - w / 2, giua_san, MAU_HOSE, "Phân hóa giữa sàn (HOSE vs HNX)"),
        (x + w / 2, giua_nganh, MAU_NGANH, "Phân hóa giữa ngành (trong cùng sàn)"),
    ):
        hop_le = np.isfinite(gia_tri)
        ax.bar(vi_tri[hop_le], gia_tri[hop_le], width=w, color=mau, label=nhan)
        for vx, vy in zip(vi_tri[hop_le], gia_tri[hop_le]):
            ax.annotate(
                f"{vy:.2f}", (vx, vy), xytext=(0, 3), textcoords="offset points",
                ha="center", va="bottom", fontsize=8.5, color=mau, fontweight="bold",
            )
        vi_tri_thieu.extend(vi_tri[~hop_le])
    if vi_tri_thieu:
        ax.scatter(
            vi_tri_thieu, np.full(len(vi_tri_thieu), 0.04),
            transform=ax.get_xaxis_transform(), marker="x", color="#555555",
            label="Thiếu dữ liệu", zorder=3,
        )

    nhan_nam = [f"{n}\nn={so_nganh}" for n, so_nganh in zip(nam, du_lieu["so_nganh_chung"])]
    ax.set_xticks(x, nhan_nam, fontsize=10)
    ax.set_xlim(-0.5, len(nam) - 0.5)
    ax.set_xlabel("Năm", fontsize=10.5, fontweight="bold")
    ax.set_ylabel("Mức chênh lệch độ biến động (điểm %)", fontsize=10.5, fontweight="bold")
    ax.set_title(
        "Hình 2: So sánh hai thước đo phân hóa độ biến động qua các năm",
        fontsize=12.5,
        fontweight="bold",
        pad=14,
    )
    gia_tri = np.concatenate([giua_san, giua_nganh])
    ymax = gia_tri[np.isfinite(gia_tri)].max(initial=0)
    ax.set_ylim(0, max(1.0, float(ymax) * 1.18))
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", frameon=True, fontsize=9.5)

    fig.tight_layout()
    return _luu_hinh(fig, duong_dan, dpi)


def ve_hinh_3_dong_gop_rui_ro(b3: pd.DataFrame, duong_dan: str | Path, *, dpi: int = 200) -> Path:
    """Vẽ Hình 3 để xếp hạng đóng góp phương sai của các ngành.

    Tham so:
        b3: Bảng có tên ngành, tỷ trọng bình quân và tỷ lệ đóng góp tính bằng phần trăm.
        duong_dan: Đường dẫn tệp ảnh cần ghi.
        dpi: Độ phân giải của ảnh, tính bằng điểm trên inch.
    Tra ve:
        Đường dẫn ảnh xếp hạng, có hiển thị đóng góp âm nếu có. Khi mọi đóng góp
        đều thiếu hoặc không hữu hạn, ảnh hiển thị thông báo thay cho các thanh.
    Ngoai le:
        DuLieuError: Bảng rỗng hoặc thiếu cột bắt buộc.
        OSError: Không thể tạo thư mục hoặc ghi tệp ảnh.
    """
    kiem_tra_cot(b3, COT_B3)
    if b3.empty:
        raise DuLieuError("Bảng B3 rỗng, không thể vẽ Hình 3")

    dong_gop_so = pd.to_numeric(b3["dong_gop_pct"], errors="coerce")
    du_lieu = b3.assign(dong_gop_pct=dong_gop_so).loc[np.isfinite(dong_gop_so)]
    if du_lieu.empty:
        thong_bao = "Không có số liệu đóng góp phương sai hợp lệ."
        if "trang_thai" in b3:
            trang_thai = b3["trang_thai"].fillna("")
            if trang_thai.eq("phuong_sai_bang_0").all():
                thong_bao = "Phương sai danh mục bằng 0.\nĐóng góp theo ngành không xác định."
            elif trang_thai.eq("phuong_sai_khong_vuot_nguong").all():
                thong_bao = (
                    "Phương sai danh mục dương nhưng không vượt ngưỡng cấu hình.\n"
                    "Đóng góp theo ngành không xác định."
                )
        fig = _tao_hinh((11.5, 5.2))
        ax = fig.subplots()
        ax.set_title(
            "Hình 3: Đóng góp phương sai theo ngành", fontsize=12.5, fontweight="bold", pad=14,
        )
        ax.set_axis_off()
        ax.text(0.5, 0.5, thong_bao, transform=ax.transAxes, ha="center", va="center", fontsize=12)
        return _luu_hinh(fig, duong_dan, dpi)

    du_lieu = du_lieu.sort_values("dong_gop_pct", ascending=True).reset_index(drop=True)
    nganh = du_lieu["nganh"].astype(str).tolist()
    dong_gop = du_lieu["dong_gop_pct"].to_numpy(dtype=float)
    ty_trong = du_lieu["ty_trong_binh_quan_pct"].to_numpy(dtype=float)

    fig = _tao_hinh((11.5, max(5.2, 0.52 * len(nganh) + 1.6)))
    ax = fig.subplots()
    y = np.arange(len(nganh))

    mau_cot = []
    max_val = float(np.max(dong_gop))
    for v in dong_gop:
        if v < 0:
            mau_cot.append(MAU_RUI_RO_AM)
        elif np.isclose(v, max_val):
            mau_cot.append(MAU_RUI_RO_CAO)
        else:
            mau_cot.append(MAU_RUI_RO_THUONG)

    ax.barh(y, dong_gop, height=0.62, color=mau_cot, edgecolor="none")
    ax.axvline(0, color="#555555", linewidth=0.9, linestyle="--")

    for i, (cr, wt) in enumerate(zip(dong_gop, ty_trong)):
        nhan = f"{cr:.2f}% (tỷ trọng: {wt:.2f}%)"
        if cr >= 0:
            do_dam = "bold" if np.isclose(cr, max_val) else "normal"
            ax.text(cr + 0.6, y[i], nhan, va="center", ha="left", fontsize=9, fontweight=do_dam)
        else:
            ax.text(cr - 0.6, y[i], nhan, va="center", ha="right", fontsize=9)

    ax.set_yticks(y)
    ax.set_yticklabels(nganh, fontsize=9.5, fontweight="bold")
    ax.set_xlabel(
        "Tỷ lệ đóng góp vào phương sai danh mục mẫu (%)", fontsize=10.5, fontweight="bold",
    )
    ax.set_title(
        "Hình 3: Xếp hạng tỷ lệ đóng góp phương sai theo ngành (danh mục mẫu trọng số bằng nhau)",
        fontsize=12.5,
        fontweight="bold",
        pad=14,
    )
    vmin = min(0.0, float(np.min(dong_gop)))
    vmax = max(0.0, float(np.max(dong_gop)))
    ax.set_xlim(vmin - (8.0 if vmin < 0 else 1.0), vmax + 14.0)
    ax.grid(axis="x", linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    from matplotlib.patches import Patch
    chu_giai = [
        Patch(facecolor=MAU_RUI_RO_CAO, label="Ngành đóng góp rủi ro cao nhất"),
        Patch(facecolor=MAU_RUI_RO_THUONG, label="Các ngành đóng góp dương khác"),
    ]
    if np.any(dong_gop < 0):
        chu_giai.append(Patch(facecolor=MAU_RUI_RO_AM, label="Ngành đóng góp âm (giảm phương sai)"))
    ax.legend(handles=chu_giai, loc="lower right", frameon=True, fontsize=9)

    fig.tight_layout()
    return _luu_hinh(fig, duong_dan, dpi)


def ve_tat_ca_bieu_do(
    b1: pd.DataFrame,
    b2: pd.DataFrame,
    b3: pd.DataFrame,
    thu_muc_ra: str | Path | None = None,
    *,
    dpi: int = 200,
) -> dict[str, Path]:
    """Vẽ từ ba bảng đã tổng hợp và đưa ảnh vào thư mục đích sau khi vẽ đủ ba hình.

    Tham so:
        b1: Bảng lợi suất và độ biến động theo ngành, sàn và năm.
        b2: Bảng so sánh hai thước đo phân hóa độ biến động theo năm.
        b3: Bảng tỷ lệ đóng góp phương sai và tỷ trọng bình quân theo ngành.
        thu_muc_ra: Thư mục chứa ảnh PNG. Nếu là None, dùng thư mục con bieu_do
            trong đường dẫn results của cấu hình.
        dpi: Độ phân giải của mỗi ảnh, tính bằng điểm trên inch.
    Tra ve:
        Từ điển ánh xạ các khóa hinh_1, hinh_2 và hinh_3 tới đường dẫn ảnh PNG.
    Ngoai le:
        DuLieuError: Bảng rỗng, thiếu cột bắt buộc, B1 thiếu dữ liệu ngành hợp lệ
            hoặc cấu hình thư mục mặc định không hợp lệ.
        OSError: Không thể tạo thư mục, ghi ảnh hoặc chuyển ảnh tới thư mục đích.
    """
    if thu_muc_ra is None:
        dich = CauHinh().duong_dan("results") / "bieu_do"
    else:
        dich = Path(thu_muc_ra)
    dich.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dich) as thu_muc_tam:
        tam = Path(thu_muc_tam)
        cac_hinh = {
            "hinh_1": ve_hinh_1_nganh_san(b1, tam / "h1_loi_suat_bien_dong_nganh_san.png", dpi=dpi),
            "hinh_2": ve_hinh_2_phan_hoa(b2, tam / "h2_phan_hoa_theo_nam.png", dpi=dpi),
            "hinh_3": ve_hinh_3_dong_gop_rui_ro(
                b3, tam / "h3_dong_gop_phuong_sai_nganh.png", dpi=dpi,
            ),
        }
        return {khoa: thay_tep_tu_ban_tam(tep, dich / tep.name) for khoa, tep in cac_hinh.items()}


class BoBieuDo:
    """Tính ba bảng từ dữ liệu giá sạch và xuất các biểu đồ tương ứng.

    Dùng cấu hình đồ án để xác định ngưỡng phân tích và ngưỡng tính rủi ro.
    Phương thức ve trả về các đường dẫn ảnh theo thứ tự Hình 1 đến Hình 3.
    """

    def __init__(self, cau_hinh: CauHinh) -> None:
        """Nhận cấu hình dùng cho cả phép phân tích và phép tính rủi ro.

        Tham so:
            cau_hinh: Cấu hình phân tích của đồ án.
        Tra ve:
            None.
        Ngoai le:
            Không có ngoại lệ riêng trong bước lưu cấu hình.
        """
        self._cau_hinh = cau_hinh

    def ve(
        self, df: pd.DataFrame, thu_muc_ra: str | Path, *,
        lich_phien: pd.DatetimeIndex | None = None,
    ) -> list[Path]:
        """Vẽ ba biểu đồ từ dữ liệu theo sàn đã xác minh.

        Tham so:
            df: Bảng giá theo phiên đã làm sạch.
            thu_muc_ra: Thư mục chứa các PNG.
            lich_phien: Lịch đầy đủ đã dùng để gán cột phien. Cần truyền cùng lịch
                với B1 và B2 khi bảng giá có thể thiếu phiên ở đầu hoặc cuối năm.
        Tra ve:
            Đường dẫn PNG theo thứ tự Hình 1 đến Hình 3.
        Ngoai le:
            DuLieuError: Lịch hoặc cấu hình DPI không hợp lệ, hoặc dữ liệu không đủ để vẽ.
            OSError: Không thể tạo thư mục hoặc ghi tệp ảnh.
        """
        dpi = self._cau_hinh.phan_tich.get("figure_dpi", 200)
        if type(dpi) is not int or dpi < 150:
            raise DuLieuError("analysis.figure_dpi phải là số nguyên từ 150 trở lên")

        phan_tich = BoPhanTich(self._cau_hinh, lich_phien=lich_phien)
        b1 = phan_tich.tong_hop(df, KHOA_NGANH_SAN_NAM)
        b2 = phan_tich.phan_hoa(df)
        b3 = BoRuiRo(self._cau_hinh).tinh_theo_san_xac_minh(df)
        return list(ve_tat_ca_bieu_do(b1, b2, b3, thu_muc_ra, dpi=dpi).values())


def ve_bieu_do(df: pd.DataFrame, thu_muc_ra: str | Path) -> list[Path]:
    """Vẽ ba hình từ bảng giá sạch.

    Tham so:
        df: Bảng giá đã làm sạch còn đủ các mốc phiên đầu và cuối năm.
            Với mẫu cắt phiên, dùng BoBieuDo.ve kèm lịch hoặc vẽ từ ba bảng đã tính.
        thu_muc_ra: Thư mục chứa các PNG.
    Tra ve:
        Đường dẫn PNG theo thứ tự Hình 1 đến Hình 3.
    Ngoai le:
        DuLieuError: Cấu hình mặc định không hợp lệ hoặc dữ liệu thiếu, sai lược đồ
            hay chưa đủ mẫu.
        OSError: Không thể tạo thư mục hoặc ghi tệp ảnh.
    """
    return BoBieuDo(CauHinh()).ve(df, thu_muc_ra)
