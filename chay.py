"""Điểm vào dòng lệnh của đồ án phân tích cổ phiếu."""

import argparse
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def _kiem_tra_dich(tep: Path, goc: Path, nguon_chi_doc: tuple[Path, ...]) -> None:
    """Kiểm tra tệp và thư mục đích trước khi ghi."""
    from src.vn_stock_analysis.lop_co_so import DuLieuError

    for dich in (tep.parent.resolve(), tep.resolve()):
        if not dich.is_relative_to(goc):
            raise DuLieuError(f"Đường dẫn đầu ra phải nằm trong gốc dự án: {tep}")
        if any(dich.is_relative_to(nguon) for nguon in nguon_chi_doc):
            raise DuLieuError(f"Không được ghi đầu ra vào vùng dữ liệu nguồn: {tep}")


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

    if tham_so.giai_doan != "nap":
        print(f"[loi] {tham_so.giai_doan}: Giai đoạn chưa triển khai.", file=sys.stderr)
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
        for tep in (tep_gia, tep_lich, tep_nhat_ky):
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
        logging.info("Bắt đầu nap | cấu hình=%s", tham_so.cau_hinh)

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
            logging.error("nap | %s", loi)
        print(f"[loi] nap: {loi}", file=sys.stderr)
        return 1

    print("[xong] nap")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
