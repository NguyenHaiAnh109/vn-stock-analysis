"""Điểm vào dòng lệnh của đồ án phân tích cổ phiếu."""

import argparse
import json
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

    from src.vn_stock_analysis.cau_hinh import CauHinh


def _kiem_tra_dich(tep: Path, goc: Path, nguon_chi_doc: tuple[Path, ...]) -> None:
    """Kiểm tra tệp và thư mục đích trước khi ghi."""
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    for dich in (tep.parent.resolve(), tep.resolve()):
        if not dich.is_relative_to(goc):
            raise DuLieuError(f"Đường dẫn đầu ra phải nằm trong gốc dự án: {tep}")
        if any(dich.is_relative_to(nguon) for nguon in nguon_chi_doc):
            raise DuLieuError(f"Không được ghi đầu ra vào vùng dữ liệu nguồn: {tep}")


def _lam_sach(
    cau_hinh: "CauHinh", tep_gia: Path, tep_lich: Path, tep_sach: Path, tep_thong_ke: Path,
) -> None:
    """Làm sạch bảng trung gian và kiểm tra ordinal theo lịch đã nạp."""
    import pandas as pd

    from src.vn_stock_analysis.lam_sach import BoLamSach
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    bang_lich = _doc_csv(tep_lich, {"phien": "string", "ngay": "string"})
    if bang_lich.empty or bang_lich.columns.tolist() != ["phien", "ngay"]:
        raise DuLieuError(f"{tep_lich}: Lịch phải có dữ liệu và đúng hai cột phien, ngay")
    if bang_lich["phien"].isna().any() or bang_lich["phien"].tolist() != [
        str(phien) for phien in range(len(bang_lich))
    ]:
        raise DuLieuError(f"{tep_lich}: Cột phien phải là dãy số nguyên liên tục từ 0")

    ngay = bang_lich["ngay"]
    lich = pd.DatetimeIndex(pd.to_datetime(ngay, format="%Y-%m-%d", errors="coerce"))
    if (
        not ngay.str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False).all()
        or lich.hasnans
        or not lich.is_unique
        or not lich.is_monotonic_increasing
    ):
        raise DuLieuError(f"{tep_lich}: Cột ngay phải có ngày ISO hợp lệ, duy nhất và tăng dần")

    truoc = _doc_csv(tep_gia, dict.fromkeys(("ma", "ngay", "san", "nganh", "phien"), "string"))
    try:
        sau = BoLamSach(cau_hinh).lam_sach(truoc)
    except DuLieuError as loi:
        raise DuLieuError(f"{tep_gia}: {loi}") from loi

    phien_lich = lich.get_indexer(sau["ngay"])
    sai = (phien_lich < 0) | (phien_lich != sau["phien"].to_numpy())
    if sai.any():
        dong = sau.loc[sai, ["ma", "ngay", "phien"]].iloc[0]
        raise DuLieuError(
            f"{tep_gia}: Cột ngay, phien của mã {dong.ma} ngày {dong.ngay:%Y-%m-%d} "
            f"(phien={dong.phien}) không khớp {tep_lich.name}"
        )

    dem = sau.attrs["thong_ke_lam_sach"]
    thong_ke = {
        "so_dong_tho": len(truoc),
        "so_dong_sach": len(sau),
        "thong_ke_lam_sach": dem,
    }
    tep_sach.parent.mkdir(parents=True, exist_ok=True)
    with (
        TemporaryDirectory(dir=tep_sach.parent) as tam_sach,
        TemporaryDirectory(dir=tep_thong_ke.parent) as tam_thong_ke,
    ):
        csv_tam = Path(tam_sach) / tep_sach.name
        json_tam = Path(tam_thong_ke) / tep_thong_ke.name
        sau.to_csv(csv_tam, index=False, encoding="utf-8", date_format="%Y-%m-%d")
        json_tam.write_text(json.dumps(thong_ke, ensure_ascii=False, indent=2) + "\n", "utf-8")
        csv_tam.replace(tep_sach)
        json_tam.replace(tep_thong_ke)

    loai = len(truoc) - len(sau)
    gia_sai = sau.attrs["so_dong_gia_khong_hop_le"]
    trung = dem["ban_ghi_trung"]
    logging.info(
        "lam-sach | vào=%d dòng giá | ra=%d dòng giá | loại=%d | "
        "giá không hợp lệ=%d | khóa/ngày thiếu, sai hoặc ngoài kỳ=%d | bản ghi trùng=%d",
        len(truoc), len(sau), loai, gia_sai, loai - gia_sai - trung, trung,
    )


def _doc_csv(tep: Path, kieu: dict[str, str]) -> "pd.DataFrame":
    """Đọc CSV, giữ nguyên token danh mục và phiên để kiểm tra."""
    import pandas as pd

    from src.vn_stock_analysis.lop_co_so import DuLieuError

    if not tep.is_file():
        raise DuLieuError(f"Thiếu tệp {tep}. Hãy chạy --giai-doan nap trước.")
    try:
        bang = pd.read_csv(tep, dtype=kieu, keep_default_na=False, na_values=[""])
    except (OSError, ValueError) as loi:
        raise DuLieuError(f"{tep}: {loi}") from loi
    if not isinstance(bang.index, pd.RangeIndex):
        raise DuLieuError(f"{tep}: Số trường trong dòng không khớp với tiêu đề cột")
    return bang


def main() -> int:
    """Chạy giai đoạn đã chọn và trả mã thoát cho hệ điều hành."""
    bo_tham_so = argparse.ArgumentParser(description="Phân tích cổ phiếu HOSE–HNX")
    bo_tham_so.add_argument(
        "--giai-doan",
        choices=("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca"),
        default="tat-ca",
    )
    bo_tham_so.add_argument("--cau-hinh", default="cau_hinh.yaml")
    tham_so = bo_tham_so.parse_args()

    giai_doan = tham_so.giai_doan
    if giai_doan not in ("nap", "lam-sach"):
        print(f"[loi] {giai_doan}: Giai đoạn chưa triển khai.", file=sys.stderr)
        return 1

    da_mo_nhat_ky = False
    try:
        from src.vn_stock_analysis.cau_hinh import CauHinh
        from src.vn_stock_analysis.nap import tao_bo_nap

        cau_hinh = CauHinh(tham_so.cau_hinh)
        goc = cau_hinh.goc.resolve()
        raw = cau_hinh.duong_dan("raw_dir")
        lich_su = cau_hinh.duong_dan("listing_history").resolve()
        nguon_chi_doc = (
            (goc / "data" / "raw").resolve(),
            (goc / "data" / "external").resolve(),
            raw.resolve(),
            lich_su,
        )
        if lich_su.parent != goc:
            nguon_chi_doc += (lich_su.parent,)

        thu_muc_trung_gian = cau_hinh.duong_dan("interim")
        tep_gia = thu_muc_trung_gian / "gia_da_ghep.csv"
        tep_lich = thu_muc_trung_gian / "lich_phien.csv"
        tep_nhat_ky = cau_hinh.duong_dan("results") / "nhat_ky.log"
        if giai_doan == "nap":
            dich = (tep_gia, tep_lich, tep_nhat_ky)
        else:
            tep_sach = cau_hinh.duong_dan("processed") / "gia_sach_theo_phien.csv"
            tep_thong_ke = thu_muc_trung_gian / "thong_ke_lam_sach.json"
            dich = (tep_sach, tep_thong_ke, tep_nhat_ky)
        for tep in dich:
            _kiem_tra_dich(tep, goc, nguon_chi_doc)

        tep_nhat_ky.parent.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            filename=tep_nhat_ky,
            encoding="utf-8",
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            force=True,
        )
        da_mo_nhat_ky = True
        logging.info("Bắt đầu %s | cấu hình=%s", giai_doan, tham_so.cau_hinh)

        if giai_doan == "lam-sach":
            _lam_sach(cau_hinh, tep_gia, tep_lich, tep_sach, tep_thong_ke)
            print("[xong] lam-sach")
            return 0

        bang_gia, lich_phien = tao_bo_nap(cau_hinh).nap_kem_lich(raw)
        bang_lich = lich_phien.to_frame(index=False, name="ngay")
        bang_lich.insert(0, "phien", range(len(bang_lich)))

        thu_muc_trung_gian.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=thu_muc_trung_gian) as thu_muc_tam:
            tam = Path(thu_muc_tam)
            for bang, tep in ((bang_gia, tep_gia), (bang_lich, tep_lich)):
                bang.to_csv(tam / tep.name, index=False, encoding="utf-8", date_format="%Y-%m-%d")
            for tep in (tep_gia, tep_lich):
                (tam / tep.name).replace(tep)

        logging.info(
            "nap | vào=%d dòng giá | ra=%d dòng giá | loại=0 | "
            "giữ mọi dòng giá khi ghép | lịch=%d phiên",
            len(bang_gia), len(bang_gia), len(bang_lich),
        )
    except Exception as loi:
        if da_mo_nhat_ky:
            logging.error("%s | %s", giai_doan, loi)
        print(f"[loi] {giai_doan}: {loi}", file=sys.stderr)
        return 1

    print("[xong] nap")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
