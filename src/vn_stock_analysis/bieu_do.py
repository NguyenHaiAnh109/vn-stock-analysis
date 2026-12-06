"""Vẽ ba biểu đồ tổng hợp kết quả phân tích HOSE–HNX (2016–2025)."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import DuLieuError, kiem_tra_cot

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
    p = Path(duong_dan)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _cau_hinh_font() -> None:
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "sans-serif"]


def ve_hinh_1_nganh_san(b1: pd.DataFrame, duong_dan: str | Path) -> Path:
    """Hình 1: So sánh trung vị lợi suất và biến động năm theo ngành–sàn (từ bảng B1)."""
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

    _cau_hinh_font()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, max(5.5, 0.55 * len(thu_tu) + 1.8)), sharey=True)
    y = np.arange(len(thu_tu))
    h = 0.36

    for ax, bang, nhan_x, tieu_de_con in [
        (ax1, ls_pivot, "Trung vị lợi suất năm (%)", "A. Trung vị lợi suất năm theo ngành – sàn"),
        (ax2, bd_pivot, "Trung vị biến động năm (%)", "B. Trung vị độ biến động năm theo ngành – sàn"),
    ]:
        hose_vals = bang["HOSE"].to_numpy(dtype=float) if "HOSE" in bang.columns else np.full(len(thu_tu), np.nan)
        hnx_vals = bang["HNX"].to_numpy(dtype=float) if "HNX" in bang.columns else np.full(len(thu_tu), np.nan)

        bars_hose = ax.barh(y + h / 2, np.nan_to_num(hose_vals, nan=0.0), height=h, color=MAU_HOSE, label="HOSE")
        bars_hnx = ax.barh(y - h / 2, np.nan_to_num(hnx_vals, nan=0.0), height=h, color=MAU_HNX, label="HNX")

        for idx, (val_hose, val_hnx) in enumerate(zip(hose_vals, hnx_vals)):
            if np.isfinite(val_hose):
                offset = 0.8 if val_hose >= 0 else -0.8
                ha = "left" if val_hose >= 0 else "right"
                ax.text(val_hose + offset, y[idx] + h / 2, f"{val_hose:.1f}%", va="center", ha=ha, fontsize=8.5, color="#1a1a1a")
            else:
                bars_hose[idx].set_alpha(0.0)
            if np.isfinite(val_hnx):
                offset = 0.8 if val_hnx >= 0 else -0.8
                ha = "left" if val_hnx >= 0 else "right"
                ax.text(val_hnx + offset, y[idx] - h / 2, f"{val_hnx:.1f}%", va="center", ha=ha, fontsize=8.5, color="#1a1a1a")
            else:
                bars_hnx[idx].set_alpha(0.0)

        ax.axvline(0, color="#666666", linewidth=0.9, linestyle="--")
        ax.set_xlabel(nhan_x, fontsize=10, fontweight="bold")
        ax.set_title(tieu_de_con, fontsize=11, fontweight="bold", pad=10)
        ax.grid(axis="x", linestyle=":", alpha=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        vals_all = np.concatenate([hose_vals[np.isfinite(hose_vals)], hnx_vals[np.isfinite(hnx_vals)]])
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
    fig.suptitle(
        "Hình 1: So sánh lợi suất và độ biến động theo ngành – sàn (trung vị giai đoạn 2016–2025)",
        fontsize=13,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])

    out = _chuan_bi_duong_dan(duong_dan)
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out


def ve_hinh_2_phan_hoa(b2: pd.DataFrame, duong_dan: str | Path) -> Path:
    """Hình 2: So sánh thước đo phân hóa giữa sàn và giữa ngành qua các năm (từ bảng B2)."""
    kiem_tra_cot(b2, COT_B2)
    if b2.empty:
        raise DuLieuError("Bảng B2 rỗng, không thể vẽ Hình 2")

    du_lieu = b2.sort_values("nam").reset_index(drop=True)
    nam = du_lieu["nam"].to_numpy()
    giua_san = pd.to_numeric(du_lieu["giua_san_diem_pct"], errors="coerce").to_numpy()
    giua_nganh = pd.to_numeric(du_lieu["giua_nganh_diem_pct"], errors="coerce").to_numpy()

    _cau_hinh_font()
    fig, ax = plt.subplots(figsize=(11.5, 5.8))
    x = np.arange(len(nam))
    w = 0.36

    ax.bar(x - w / 2, np.nan_to_num(giua_san, nan=0.0), width=w, color=MAU_HOSE, label="Phân hóa giữa sàn (HOSE vs HNX)")
    ax.bar(x + w / 2, np.nan_to_num(giua_nganh, nan=0.0), width=w, color=MAU_NGANH, label="Phân hóa giữa ngành (trong cùng sàn)")

    for i, (vs, vn) in enumerate(zip(giua_san, giua_nganh)):
        if np.isfinite(vs):
            ax.text(x[i] - w / 2, vs + 0.3, f"{vs:.2f}", ha="center", va="bottom", fontsize=8.5, color=MAU_HOSE, fontweight="bold")
        if np.isfinite(vn):
            ax.text(x[i] + w / 2, vn + 0.3, f"{vn:.2f}", ha="center", va="bottom", fontsize=8.5, color=MAU_NGANH, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels([str(int(n)) for n in nam], fontsize=10)
    ax.set_xlabel("Năm", fontsize=10.5, fontweight="bold")
    ax.set_ylabel("Mức chênh lệch độ biến động (điểm %)", fontsize=10.5, fontweight="bold")
    ax.set_title(
        "Hình 2: So sánh hai thước đo phân hóa độ biến động qua các năm (2016–2025)",
        fontsize=12.5,
        fontweight="bold",
        pad=14,
    )
    ymax = np.nanmax(np.concatenate([giua_san, giua_nganh])) if np.any(np.isfinite(np.concatenate([giua_san, giua_nganh]))) else 10.0
    ax.set_ylim(0, float(ymax) * 1.18)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", frameon=True, fontsize=9.5)

    fig.tight_layout()
    out = _chuan_bi_duong_dan(duong_dan)
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out


def ve_hinh_3_dong_gop_rui_ro(b3: pd.DataFrame, duong_dan: str | Path) -> Path:
    """Hình 3: Xếp hạng tỷ lệ đóng góp phương sai theo ngành (từ bảng B3)."""
    kiem_tra_cot(b3, COT_B3)
    if b3.empty:
        raise DuLieuError("Bảng B3 rỗng, không thể vẽ Hình 3")

    du_lieu = b3.dropna(subset=["dong_gop_pct"]).copy()
    if du_lieu.empty:
        raise DuLieuError("Không có giá trị đóng góp phương sai hợp lệ để vẽ Hình 3")

    du_lieu = du_lieu.sort_values("dong_gop_pct", ascending=True).reset_index(drop=True)
    nganh = du_lieu["nganh"].astype(str).tolist()
    dong_gop = du_lieu["dong_gop_pct"].to_numpy(dtype=float)
    ty_trong = du_lieu["ty_trong_binh_quan_pct"].to_numpy(dtype=float)

    _cau_hinh_font()
    fig, ax = plt.subplots(figsize=(11.5, max(5.2, 0.52 * len(nganh) + 1.6)))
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
            ax.text(cr + 0.6, y[i], nhan, va="center", ha="left", fontsize=9, fontweight="bold" if np.isclose(cr, max_val) else "normal")
        else:
            ax.text(cr - 0.6, y[i], nhan, va="center", ha="right", fontsize=9)

    ax.set_yticks(y)
    ax.set_yticklabels(nganh, fontsize=9.5, fontweight="bold")
    ax.set_xlabel("Tỷ lệ đóng góp vào phương sai danh mục mẫu (%)", fontsize=10.5, fontweight="bold")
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
    out = _chuan_bi_duong_dan(duong_dan)
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out


def ve_tat_ca_bieu_do(
    b1: pd.DataFrame,
    b2: pd.DataFrame,
    b3: pd.DataFrame,
    thu_muc_ra: str | Path | None = None,
) -> dict[str, Path]:
    """Vẽ và lưu cả ba biểu đồ PNG vào thư mục đầu ra (mặc định: ket_qua/bieu_do)."""
    if thu_muc_ra is None:
        dich = CauHinh().duong_dan("results") / "bieu_do"
    else:
        dich = Path(thu_muc_ra)
    dich.mkdir(parents=True, exist_ok=True)

    return {
        "hinh_1": ve_hinh_1_nganh_san(b1, dich / "hinh_1_loi_suat_bien_dong_nganh_san.png"),
        "hinh_2": ve_hinh_2_phan_hoa(b2, dich / "hinh_2_phan_hoa_theo_nam.png"),
        "hinh_3": ve_hinh_3_dong_gop_rui_ro(b3, dich / "hinh_3_dong_gop_phuong_sai_nganh.png"),
    }
