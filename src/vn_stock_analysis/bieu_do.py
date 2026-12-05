"""Vẽ ba hình kết quả: lợi suất và biến động, mức phân hóa, đóng góp phương sai."""

from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from .cau_hinh import CauHinh
from .lop_co_so import DuLieuError, kiem_tra_cot
from .phan_tich import KHOA_NGANH_SAN_NAM, BoPhanTich, BoRuiRo

DPI_TOI_THIEU = 150
MAU_SAN = {"HOSE": "#0072B2", "HNX": "#E69F00"}
MAU_DUONG = "#009E73"
MAU_AM = "#D55E00"


class Hinh(ABC):
    """Giao diện chung: mỗi hình nhận một bảng kết quả, dựng Figure và lưu PNG."""

    ten_tep: str = ""
    cot_bat_buoc: frozenset[str] = frozenset()

    def __init__(self, bang: pd.DataFrame, dpi: int = DPI_TOI_THIEU) -> None:
        """Nhận bảng kết quả đã tính.

        Tham so:
            bang: Bảng dữ liệu của hình.
            dpi: Độ phân giải khi lưu, không thấp hơn 150.
        Ngoai le:
            DuLieuError: Bảng rỗng, thiếu cột bắt buộc hoặc dpi quá thấp.
        """
        kiem_tra_cot(bang, set(self.cot_bat_buoc))
        if bang.empty:
            raise DuLieuError(f"{type(self).__name__}: Bảng dữ liệu rỗng")
        if type(dpi) is not int or dpi < DPI_TOI_THIEU:
            raise DuLieuError(f"dpi phải là số nguyên từ {DPI_TOI_THIEU} trở lên")
        self._bang = bang.copy()
        self._dpi = dpi

    @abstractmethod
    def dung(self) -> Figure:
        """Dựng Figure của hình, chưa ghi ra tệp.

        Tra ve:
            Đối tượng Figure đủ nhãn trục, đơn vị và chú giải.
        """

    def luu(self, thu_muc_ra: Path) -> Path:
        """Dựng hình và lưu thành PNG trong thư mục đích.

        Tham so:
            thu_muc_ra: Thư mục chứa tệp PNG, tự tạo nếu chưa có.
        Tra ve:
            Đường dẫn tệp PNG đã ghi.
        """
        hinh = self.dung()
        thu_muc_ra.mkdir(parents=True, exist_ok=True)
        duong_dan = thu_muc_ra / self.ten_tep
        hinh.savefig(duong_dan, dpi=self._dpi)
        return duong_dan

    def __len__(self) -> int:
        """Trả về số dòng của bảng đang vẽ."""
        return len(self._bang)

    def __repr__(self) -> str:
        """Trả về tên hình, số dòng dữ liệu và độ phân giải."""
        return f"{type(self).__name__}(so_dong={len(self)}, dpi={self._dpi})"


class HinhLoiSuatBienDong(Hinh):
    """Hình 1: lợi suất và biến động theo ngành–sàn, mỗi thước đo một panel riêng."""

    ten_tep = "h1_loi_suat_bien_dong_nganh_san.png"
    cot_bat_buoc = frozenset({
        "nganh", "san", "nam", "trung_vi_loi_suat_pct", "trung_vi_bien_dong_pct",
    })

    def __init__(
        self, bang: pd.DataFrame, dpi: int = DPI_TOI_THIEU, so_nam_toi_thieu: int = 3,
    ) -> None:
        """Nhận bảng ngành–sàn–năm và số năm tối thiểu để vẽ một nhóm.

        Tham so:
            bang: Bảng tổng hợp theo ngành, sàn, năm.
            dpi: Độ phân giải khi lưu.
            so_nam_toi_thieu: Nhóm có ít năm đủ mẫu hơn mức này không được vẽ.
        Ngoai le:
            DuLieuError: Bảng không hợp lệ hoặc số năm tối thiểu nhỏ hơn 1.
        """
        super().__init__(bang, dpi)
        if type(so_nam_toi_thieu) is not int or so_nam_toi_thieu < 1:
            raise DuLieuError("so_nam_toi_thieu phải là số nguyên từ 1 trở lên")
        self._so_nam = so_nam_toi_thieu

    def tong_hop_nhom(self, cot: str) -> pd.DataFrame:
        """Gộp một thước đo qua các năm cho từng nhóm ngành–sàn.

        Tham so:
            cot: Tên cột thước đo trong bảng đầu vào.
        Tra ve:
            Trung vị, nhỏ nhất, lớn nhất qua các năm và số năm có số liệu; chỉ gồm
            nhóm đủ số năm tối thiểu.
        """
        nhom = self._bang.dropna(subset=[cot]).groupby(["nganh", "san"])[cot]
        gop = nhom.agg(giua="median", thap="min", cao="max", so_nam="count")
        return gop.loc[gop["so_nam"].ge(self._so_nam)]

    def dung(self) -> Figure:
        """Dựng hai panel cột nhóm HOSE–HNX: lợi suất ở trên, biến động ở dưới."""
        hinh = Figure(figsize=(11, 9), layout="constrained")
        hinh.get_layout_engine().set(rect=(0, 0.05, 1, 0.95))
        truc = hinh.subplots(2, 1, sharex=True)
        cho = [
            ("trung_vi_loi_suat_pct", "Lợi suất quy đổi năm (%/năm)"),
            ("trung_vi_bien_dong_pct", "Biến động quy đổi năm (%/năm)"),
        ]
        gop = [self.tong_hop_nhom(cot) for cot, _ in cho]
        cac_nganh = sorted({nganh for bang in gop for nganh in bang.index.get_level_values(0)})
        for ax, bang, (_, nhan) in zip(truc, gop, cho):
            self._ve_panel(ax, bang, cac_nganh, nhan)
        truc[1].set_xticks(range(len(cac_nganh)), cac_nganh, rotation=30, ha="right")
        truc[1].set_xlabel("Ngành (ICB cấp 1)")
        hinh.suptitle("Lợi suất và biến động theo ngành và sàn, giai đoạn 2016–2025")
        hinh.text(
            0.01, 0.01,
            "Cột: trung vị qua các năm của trung vị nhóm. Thanh sai số: nhỏ nhất–lớn nhất "
            f"qua các năm. Chỉ vẽ nhóm có ít nhất {self._so_nam} năm đủ mẫu.",
            fontsize=8, ha="left", va="bottom",
        )
        return hinh

    @staticmethod
    def _ve_panel(ax: Axes, gop: pd.DataFrame, cac_nganh: list[str], nhan_y: str) -> None:
        rong = 0.38
        for chi_so, san in enumerate(MAU_SAN):
            dong = [
                (i, gop.loc[(nganh, san)])
                for i, nganh in enumerate(cac_nganh) if (nganh, san) in gop.index
            ]
            if not dong:
                continue
            vi_tri = np.array([i for i, _ in dong]) + (chi_so - 0.5) * rong
            giua = np.array([d["giua"] for _, d in dong])
            sai_so = [
                giua - np.array([d["thap"] for _, d in dong]),
                np.array([d["cao"] for _, d in dong]) - giua,
            ]
            ax.bar(vi_tri, giua, width=rong, color=MAU_SAN[san], label=san,
                   yerr=sai_so, capsize=3, error_kw={"elinewidth": 1})
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_ylabel(nhan_y)
        ax.grid(axis="y", alpha=0.3)
        if ax.containers:
            ax.legend(title="Sàn")
        else:
            ax.text(0.5, 0.5, "Không đủ dữ liệu để vẽ", ha="center", va="center",
                    transform=ax.transAxes)


class HinhPhanHoa(Hinh):
    """Hình 2: hai thước đo phân hóa biến động qua các năm, cùng đơn vị điểm phần trăm."""

    ten_tep = "h2_phan_hoa_theo_nam.png"
    cot_bat_buoc = frozenset({
        "nam", "so_nganh_chung", "giua_san_diem_pct", "giua_nganh_diem_pct",
    })

    def dung(self) -> Figure:
        """Dựng đường theo năm; trục tung bắt đầu từ 0 vì cả hai đều là chênh lệch tuyệt đối."""
        bang = self._bang.sort_values("nam")
        hinh = Figure(figsize=(10, 6), layout="constrained")
        ax = hinh.subplots()
        ax.plot(bang["nam"], bang["giua_san_diem_pct"], marker="o", color=MAU_SAN["HOSE"],
                label="Giữa hai sàn, trong cùng ngành")
        ax.plot(bang["nam"], bang["giua_nganh_diem_pct"], marker="s", color=MAU_AM,
                label="Giữa các cặp ngành, trong cùng sàn")
        ax.set_ylim(bottom=0)
        ax.set_xticks(
            bang["nam"],
            [f"{nam}\n(n={so})" for nam, so in zip(bang["nam"], bang["so_nganh_chung"])],
        )
        ax.set_xlabel("Năm (n = số ngành đủ mẫu ở cả hai sàn)")
        ax.set_ylabel("Chênh lệch tuyệt đối trung bình của biến động năm (điểm phần trăm)")
        ax.set_title("Mức phân hóa biến động theo sàn và theo ngành (trục tung bắt đầu từ 0)")
        ax.legend(title="Thước đo")
        ax.grid(alpha=0.3)
        return hinh


class HinhDongGopPhuongSai(Hinh):
    """Hình 3: xếp hạng đóng góp phương sai của từng ngành, giữ cả giá trị âm."""

    ten_tep = "h3_dong_gop_phuong_sai_nganh.png"
    cot_bat_buoc = frozenset({"nganh", "dong_gop_pct", "ty_trong_binh_quan_pct"})

    def dung(self) -> Figure:
        """Dựng cột ngang xếp giảm dần, chấm đen là tỷ trọng bình quân để đối chiếu."""
        bang = self._bang.sort_values("dong_gop_pct", ascending=True, na_position="first")
        bang = bang.reset_index(drop=True)
        hinh = Figure(figsize=(10, 3.5 + 0.4 * len(bang)), layout="constrained")
        ax = hinh.subplots()
        vi_tri = np.arange(len(bang))
        if bang["dong_gop_pct"].isna().all():
            ax.text(0.5, 0.5, "Phương sai danh mục bằng 0: đóng góp không xác định",
                    ha="center", va="center", transform=ax.transAxes)
        else:
            gia_tri = bang["dong_gop_pct"].fillna(0.0)
            mau = np.where(gia_tri.lt(0), MAU_AM, MAU_DUONG)
            ax.barh(vi_tri, gia_tri, color=mau)
            ty_trong = bang["ty_trong_binh_quan_pct"]
            ax.scatter(ty_trong, vi_tri, color="black", marker="D", zorder=3)
            le = 0.015 * max(gia_tri.max(), ty_trong.max())
            for y, v, w in zip(vi_tri, gia_tri, ty_trong):
                ax.text(max(v, w, 0) + le, y, f"{v:.1f}%", va="center", fontsize=8)
            chu_giai = [Patch(color=MAU_DUONG, label="Đóng góp dương (%)")]
            if gia_tri.lt(0).any():
                chu_giai.append(Patch(color=MAU_AM, label="Đóng góp âm (%)"))
            chu_giai.append(Line2D([], [], color="black", marker="D", linestyle="",
                                   label="Tỷ trọng bình quân trong danh mục (%)"))
            ax.legend(handles=chu_giai, loc="lower right")
        ax.axvline(0, color="black", linewidth=0.8)
        ax.set_yticks(vi_tri, bang["nganh"])
        ax.set_xlabel("Phần trăm (đóng góp vào phương sai danh mục; tỷ trọng bình quân)")
        ax.set_ylabel("Ngành (ICB cấp 1)")
        ax.set_title("Xếp hạng đóng góp phương sai của danh mục mẫu theo ngành")
        ax.grid(axis="x", alpha=0.3)
        return hinh


class BoBieuDo:
    """Tính ba bảng kết quả từ bảng giá sạch rồi vẽ ba hình vào một thư mục."""

    def __init__(self, cau_hinh: CauHinh, bo_phan_tich: BoPhanTich, bo_rui_ro: BoRuiRo) -> None:
        """Nhận các bộ tính thay vì tự tạo chúng.

        Tham so:
            cau_hinh: Cấu hình, nguồn của dpi và số năm tối thiểu.
            bo_phan_tich: Bộ tính lợi suất, biến động và phân hóa.
            bo_rui_ro: Bộ tính đóng góp phương sai.
        Ngoai le:
            DuLieuError: Khi dpi hoặc số năm tối thiểu trong cấu hình không hợp lệ.
        """
        phan_tich = cau_hinh.phan_tich
        self._dpi = phan_tich.get("figure_dpi")
        self._so_nam = phan_tich.get("figure_minimum_years")
        if type(self._dpi) is not int or self._dpi < DPI_TOI_THIEU:
            raise DuLieuError(f"analysis.figure_dpi phải là số nguyên từ {DPI_TOI_THIEU} trở lên")
        if type(self._so_nam) is not int or self._so_nam < 1:
            raise DuLieuError("analysis.figure_minimum_years phải là số nguyên từ 1 trở lên")
        self._bo_phan_tich = bo_phan_tich
        self._bo_rui_ro = bo_rui_ro

    def ve(self, df: pd.DataFrame, thu_muc_ra: Path) -> list[Path]:
        """Vẽ ba hình từ bảng giá đã làm sạch.

        Tham so:
            df: Bảng giá theo phiên đã làm sạch.
            thu_muc_ra: Thư mục duy nhất được ghi.
        Tra ve:
            Đường dẫn ba tệp PNG theo thứ tự Hình 1, 2, 3.
        Ngoai le:
            DuLieuError: Bảng giá hoặc kết quả tính không hợp lệ; khi đó chưa ghi tệp nào.
        """
        cac_hinh = [
            HinhLoiSuatBienDong(
                self._bo_phan_tich.tong_hop(df, KHOA_NGANH_SAN_NAM), self._dpi, self._so_nam
            ),
            HinhPhanHoa(self._bo_phan_tich.phan_hoa(df), self._dpi),
            HinhDongGopPhuongSai(self._bo_rui_ro.tinh(df), self._dpi),
        ]
        return [hinh.luu(thu_muc_ra) for hinh in cac_hinh]


def ve_bieu_do(df: pd.DataFrame, thu_muc_ra: str | Path) -> list[Path]:
    """Vẽ ba hình kết quả và lưu PNG vào thư mục đầu ra.

    Tham so:
        df: Bảng giá theo phiên đã làm sạch.
        thu_muc_ra: Thư mục chứa các tệp PNG, tự tạo nếu chưa có.
    Tra ve:
        Danh sách đường dẫn ba tệp PNG theo thứ tự Hình 1, 2, 3.
    Ngoai le:
        DuLieuError: Khi bảng giá hoặc cấu hình không hợp lệ.
    """
    cau_hinh = CauHinh()
    bo = BoBieuDo(cau_hinh, BoPhanTich(cau_hinh), BoRuiRo(cau_hinh))
    return bo.ve(df, Path(thu_muc_ra))