"""Mốc giao dịch đã đối chiếu với công bố và danh sách cuối kỳ."""

from datetime import date


# Mục STO là HOSE, mục STX là HNX. Mốc đầu là ngày bắt đầu giao dịch
# của đợt tương ứng. Mốc cuối kỳ là ngày đối chiếu, không phải ngày hủy niêm yết.
NGAY_DOI_CHIEU = date(2025, 12, 31)
NGUON_CUOI_KY = (
    "https://staticfile.hsx.vn/Uploads/UploadDocuments/2427643/"
    "FOL%2031.12.2025%20-%20VSDC.pdf"
)

MOC_DAU_HOSE = {
    "VSH": (
        date(2006, 7, 18),
        "https://www.bsi.com.vn/public/file/vsh-initial-valuation-report-final_1671426247.pdf#page=2",
    ),
    "VSC": (
        date(2008, 1, 9),
        "https://cmsv5.fiingroup.vn/medialib/Crawler/2024/2024-04/2024-04-01/"
        "20240401_20240330-VSC-BCTN-2023.pdf#page=2",
    ),
    "VRE": (
        date(2017, 11, 6),
        "https://financialfilings.com/filings/cong-ty-co-phan-vincom-retail/annual-report/2026/44998238/",
    ),
    "VPB": (
        date(2017, 8, 17),
        "https://www.vpbank.com.vn/tin-tuc/thong-cao-bao-chi/2017/"
        "1-33-ty-co-phieu-vpbank-chinh-thuc-niem-yet-tai-hose",
    ),
    "VOS": (
        date(2010, 9, 8),
        "https://vosco.vn/uploads/voscovn/news/2026_03/20260304-vos-bctc-th-kiem-toan-2025-signed_1421.pdf#page=15",
    ),
    "VNM": (
        date(2006, 1, 19),
        "https://static2.vietstock.vn/data/HOSE/2025/BCTN/VN/VNM_Baocaothuongnien_2025.pdf#page=11",
    ),
    "VND": (
        date(2021, 9, 6),
        "https://cafef.vn/du-lieu/vnd-1391548/"
        "vnd-692021-ngay-giao-dich-dau-tien-tren-hose-cua-co-phieu-chuyen-giao-dich.chn",
    ),
    "VJC": (
        date(2017, 2, 28),
        "https://www.vietjetair.com/UserFiles/file/QHCD/2017_02_10%20Thong%20Bao-Yvonne.pdf#page=1",
    ),
    "VIC": (
        date(2007, 9, 19),
        "https://ircdn.vingroup.net/storage/uploads/3_Quan%20he%20nha%20dau%20tu/QHCD_Vincom/"
        "4_Bao%20cao%20tai%20chinh/2007-%20BCTC%20hop%20nhat%20VAS%20da%20kiem%20toan_VN.pdf#page=34",
    ),
    "VIB": (
        date(2020, 11, 10),
        "https://ssc.gov.vn/webcenter/portal/ubck/pages_r/l/chitit?dDocName=APPSSCGOVVN162135420",
    ),
    "VHM": (
        date(2018, 5, 17),
        "https://www.phs.vn/tin-tuc/hose-le-trao-quyet-dinh-niem-yet-va-chao-mung-ngay-"
        "giao-dich-chinh-thuc-co-phieu-cua-cong-ty-co-phan-vinhomes/5355055",
    ),
    "VHC": (
        date(2007, 12, 24),
        "https://cafef.vn/du-lieu/vhc-694584/vhc-24122007giao-dich-lan-dau-30-trieu-co-phieu.chn",
    ),
    "VCI": (
        date(2017, 7, 7),
        "https://www.vietcap.com.vn/quan-he-co-dong/thong-bao-ve-viec-niem-yet-co-phieu-cua-"
        "cong-ty-co-phan-chung-khoan-ban-viet-tren-so-giao-dich-chung-khoan-thanh-pho-ho-chi-minh",
    ),
    "VCB": (date(2009, 6, 30), "https://www.vietcombank.com.vn/Ve-Vietcombank"),
    "TV2": (date(2019, 6, 6), "https://bantin.pecc2.com/Detail.aspx?newsID=81223"),
    "TRA": (
        date(2008, 11, 26),
        "https://traphaco.com.vn/upload/shareholder/attach/20160328-TRAPHACO-VN-WEB-Don.pdf#page=15",
    ),
    "TPB": (
        date(2018, 4, 19),
        "https://tpb.vn/tin-tuc/tin-tpbank/co%2Bphieu%2Btpbank%2Bchinh%2Bthuc%2Bchao%2Bsan%2Bhose",
    ),
    "TDM": (
        date(2018, 10, 24),
        "https://tdmwater.vn/tin-tuc-su-kien/cong-ty-co-phan-nuoc-thu-dau-mot-"
        "chinh-thuc-len-san-voi-ma-chung-khoan-tdm-436",
    ),
    "TCM": (date(2007, 10, 15), "https://cafef.vn/du-lieu/tcm/thong-tin-chung.chn"),
    "TCB": (
        date(2018, 6, 4),
        "https://techcombank.com/thong-tin/thong-bao/techcombank-chinh-thuc-niem-yet-tai-so-"
        "giao-dich-chung-khoan-tp-ho-chi-minh-vao-ngay-04-06-2018",
    ),
    "SZC": (date(2019, 1, 15), "https://sonadezi.com.vn/vi/100-trieu-co-phieu-szc-chao-san-hose/"),
    "STB": (date(2006, 7, 12), "https://tuoitre.vn/nld/kinh-te/co-phieu-sacombank-chinh-thuc-len-san-157404.htm"),
    "SSI": (
        date(2007, 10, 29),
        "https://www.ssi.com.vn/upload/files/QUANHENHADAUTU/Bao-cao-thuong-nien/"
        "Bao%20Cao%20Thuong%20Nien%202009.pdf#page=7",
    ),
    "SHB": (
        date(2021, 10, 11),
        "https://www.shb.com.vn/luong-gio-moi-cam-hung-moi-tran-day-khi-the-mang-ten-shb/",
    ),
    "SBT": (date(2008, 2, 25), "https://www.phs.vn/tin-tuc/sbt-thong-bao-niem-yet-co-phieu-tai-hose/56193"),
    "SAB": (
        date(2016, 12, 6),
        "https://sabeco.com.vn/Data/Sites/1/media/co%20dong/bao%20cao%20thuong%20nien/"
        "Bao_cao_Thuong_nien_Sabeco_2016.pdf#page=31",
    ),
    "REE": (
        date(2000, 7, 28),
        "https://staticfile.hsx.vn/Uploads/UploadDocuments/2453338/TH_Tong%20quan%20ve%20TTCKVN%20va%20HOSE_T2.2026.pdf#page=2",
    ),
    "PVT": (
        date(2007, 12, 10),
        "https://www.pvtrans.com/blog/thong-tin-co-ong-10/post/"
        "pvtrans-chinh-thuc-giao-dich-co-phieu-tren-san-giao-dich-chung-khoan-tp-hcm-3100",
    ),
    "PVD": (date(2006, 12, 5), "https://www.pvdrilling.com.vn/tin-tuc/tin-pv-drilling/pvd-buoc-ngoat-tu-san-chung-khoan"),
    "PPC": (date(2007, 1, 26), "https://cafef.vn/du-lieu/ppc-584303/ppc-niem-yet-va-ngay-giao-dich-dau-tien.chn"),
    "POW": (date(2019, 1, 14), "https://pvpower.vn/vi/post/co-phieu-pow-chinh-thuc-chao-san-hose-3475.htm"),
    "PNJ": (date(2009, 3, 23), "https://www.phs.vn/tin-tuc/pnj-chinh-thuc-niem-yet-va-giao-dich-phien-dau-tien/367240"),
    "PLX": (
        date(2017, 4, 21),
        "https://saigon.petrolimex.com.vn/nd/tin-hd/co-phieu-plx-chinh-thuc-niem-yet-tren-san-giao-dich-hose.html",
    ),
    "PHR": (
        date(2009, 8, 18),
        "https://cafef.vn/du-lieu/phr-697494/phr-18082009-niem-yet-va-ngay-giao-dich-dau-tien-81300000-co-phieu.chn",
    ),
    "PDR": (date(2010, 7, 30), "https://www.phatdat.com.vn/news/le-trao-quyet-dinh-niem-yet-cua-cong-ty-cp-phat-trien-bds-phat-dat"),
    "PC1": (date(2016, 11, 16), "https://cafef.vn/du-lieu/pc1-906094/pc1-16112016-giao-dich-dau-tien-75262914-cp.chn"),
    "PAN": (
        date(2021, 9, 7),
        "https://cafef.vn/du-lieu/pan-1419079/pan-792021-ngay-giao-dich-dau-tien-tren-hose-cua-co-phieu-chuyen-giao-dich.chn",
    ),
    "NT2": (date(2015, 6, 12), "https://pvpower.vn/vi/post/co-phieu-nt2-chinh-thuc-chao-san-hose-2067.htm"),
    "NLG": (date(2013, 4, 8), "https://cafef1.mediacdn.vn/Images/Uploaded/DuLieuDownload/2013/NLG_13CN_BCTN.pdf#page=11"),
    "NKG": (date(2011, 1, 14), "https://cafef1.mediacdn.vn/Images/Uploaded/DuLieuDownload/2016/NKG_16CN_BCTN.pdf#page=12"),
    "MWG": (date(2014, 7, 14), "https://mwg.vn/gioi-thieu"),
    "MSN": (
        date(2009, 11, 5),
        "https://www.phs.vn/tin-tuc/msn-co-phieu-von-hoa-lon-thu-8-chao-san-hose/126344",
    ),
    "MBB": (
        date(2011, 11, 1),
        "https://vnexpress.net/co-phieu-ngan-hang-quan-doi-chao-san-ngay-1-11-2736901.html",
    ),
    "KDH": (date(2010, 2, 1), "https://khangdien.vn/Data/Sites/1/media/co-dong/bao-cao-thuong-nien/bctn2010-kdh.pdf#page=24"),
    "KDC": (date(2005, 12, 12), "https://cafef.vn/du-lieu/kdc/thong-tin-chung.chn"),
    "KBC": (date(2009, 12, 18), "https://kinhbaccity.vn/Pic/files/bao-cao-thuong-nien-2009.pdf#page=6"),
    "IMP": (date(2006, 12, 4), "https://www.phs.vn/tin-tuc/mot-so-net-chinh-ve-imexpharm-imp/28164"),
    "HSG": (date(2008, 12, 5), "https://hoasengroup.vn/wp-content/uploads/2023/04/HSG_BCTN_2008-2009.pdf#page=30"),
    "HPG": (date(2007, 11, 15), "https://www.phs.vn/tin-tuc/hpg-chao-san/314847"),
    "HHV": (date(2022, 1, 20), "https://vneconomy.vn/co-phieu-hhv-len-san-hose-vao-ngay-20-1-toi.htm"),
    "HDG": (date(2010, 2, 2), "https://www.phs.vn/tin-tuc/hdg-them-mot-co-phieu-bds-thu-thach-muc-gia-cao/134421"),
    "HDB": (date(2018, 1, 5), "https://baochinhphu.vn/co-phieu-hdbank-chao-san-hose-voi-gia-33000-dong-102232958.htm"),
    "HCM": (date(2009, 5, 19), "https://vov.vn/kinh-te/hsc-niem-yet-va-giao-dich-tai-hose-112227.vov"),
    "HAH": (
        date(2015, 3, 11),
        "https://cafef.vn/du-lieu/hah-921265/hah-1132015-giao-dich-lan-dau-23196232-co-phieu.chn",
    ),
    "GVR": (
        date(2020, 3, 17),
        "https://baochinhphu.vn/4-ty-co-phieu-tap-doan-cong-nghiep-cao-su-viet-nam-len-san-hose-102269666.htm",
    ),
    "GMD": (date(2002, 4, 22), "https://data.vietnamfinance.vn/co-phieu/GMD/ho-so-doanh-nghiep"),
    "GEX": (date(2018, 1, 18), "https://www.phs.vn/tin-tuc/gex-thong-bao-niem-yet-va-ngay-giao-dich-dau-tien/5265041"),
    "GEG": (date(2019, 9, 19), "https://www.ttcgroup.vn/linh-vuc-hoat-dong/nang-luong-1/tin-tuc-khac-3/san-hose-don-them-co-phieu-dien-2"),
    "GAS": (date(2012, 5, 21), "https://cafef.vn/du-lieu/gas/thong-tin-chung.chn"),
    "FRT": (date(2018, 4, 26), "https://frt-cms-prod.s3-sgn09.fptcloud.com/2019/05/Annual-Report-2018.pdf#page=34"),
    "FPT": (
        date(2006, 12, 13),
        "https://tuoitre.vn/nld/kinh-te/gia-tham-chieu-co-phieu-fpt-cao-gap-40-lan-menh-gia-174023.htm",
    ),
    "DXG": (
        date(2009, 12, 22),
        "https://www.tinnhanhchungkhoan.vn/dxg-chao-san-hose-voi-gia-tham-chieu-40000-dongcp-post57651.html",
    ),
    "DPR": (date(2007, 11, 30), "https://cafef.vn/du-lieu/dpr/thong-tin-chung.chn"),
    "DPM": (date(2007, 11, 5), "https://dpm.vn/static/upload/users/dpm.vn/2023/03-30/20230330-DPM-AR-2022-VN.pdf#page=11"),
    "DMC": (date(2006, 12, 25), "https://cafef1.mediacdn.vn/Images/Uploaded/DuLieuDownload/2008/DMC_08CN_BCTN.pdf#page=4"),
    "DIG": (
        date(2009, 8, 19),
        "https://www.tinnhanhchungkhoan.vn/ngay-198-dig-chao-san-hose-voi-gia-tham-chieu-55000-dong-post61980.html",
    ),
    "DHG": (date(2006, 12, 21), "https://dhgpharma.com.vn/sites/default/files/2024-08/Bao%20cao%20thuong%20nien%202015%20DHG%20Pharma2.pdf#page=10"),
    "DGW": (
        date(2015, 8, 3),
        "https://static2.vietstock.vn/vietstock/2015/7/24/20150724_20150724%20-%20DGW%20-%20TB%20ngay%20giao%20dich%20lan%20dau.pdf#page=1",
    ),
    "DGC": (date(2020, 7, 28), "https://ducgiangchem.vn/thong-bao-ve-viec-niem-yet-va-ngay-giao-dich-dau-tien-2/"),
    "DCM": (date(2015, 3, 31), "https://nhandan.vn/dam-ca-mau-chinh-thuc-giao-dich-vao-ngay-31-3-2015-post228046.html"),
    "DBC": (
        date(2019, 7, 26),
        "https://www.tinnhanhchungkhoan.vn/ngay-267-dabaco-dbc-chao-san-hose-voi-gia-tham-chieu-22160-dongcp-post216319.html",
    ),
    "CTS": (date(2017, 6, 20), "https://cafef.vn/du-lieu/cts-971509/cts-2062017-giao-dich-lan-dau-90423757-cp.chn"),
    "CTR": (
        date(2022, 2, 23),
        "https://viettelconstruction.com.vn/wp-content/uploads.bak/2023/04/20230401-CTR-Bao-cao-thuong-nien-2022.pdf#page=18",
    ),
    "CTG": (date(2009, 7, 16), "https://www.vietinbank.vn/ve-chung-toi/lich-su-xay-dung-va-pt"),
    "CTD": (date(2010, 1, 20), "https://www.sggp.org.vn/co-phieu-coteccons-ctd-cho-toa-sang-post418270.html"),
    "CSV": (date(2015, 3, 18), "https://cafef.vn/du-lieu/csv-903718/csv-1832015-ngay-giao-dich-dau-tien-44200000-co-phieu.chn"),
    "CNG": (
        date(2011, 11, 23),
        "https://www.pvgas.com.vn/sanpham-dichvu/cng-viet-nam-ch237nh-thuc-ni234m-yet-tr234n-hose",
    ),
    "CII": (
        date(2006, 5, 18),
        "https://www.sggp.org.vn/co-phieu-cii-tang-gap-5-lan-menh-gia-trong-ngay-giao-dich-dau-tien-post251858.html",
    ),
    "BWE": (
        date(2017, 7, 20),
        "https://biwase.com.vn/tin-tuc/co-phieu-bwe/thong-bao-1/phien-giao-dich-dau-tien-co-phieu-biwase-tang-20-so-du-kien",
    ),
    "BVH": (
        date(2009, 6, 25),
        "https://www.baoviet.com.vn/vi/le-trao-quyet-dinh-niem-yet-va-chao-mung-ngay-giao-dich-chinh-thuc-co-phieu-tap-doan-bao-viet",
    ),
    "BID": (date(2014, 1, 24), "https://baochinhphu.vn/co-phieu-bidv-chinh-thuc-len-san-giao-dich-102158352.htm"),
    "BFC": (date(2015, 10, 7), "https://amp.vov.vn/kinh-te/doanh-nghiep/phan-bon-binh-dien-niem-yet-47640-trieu-co-phieu-438548.vov"),
    "BCM": (
        date(2020, 8, 31),
        "https://www.vietnamplus.vn/hon-103-ty-co-phieu-bcm-chinh-thuc-niem-yet-tren-hose/660415.vnp",
    ),
    "ANV": (date(2007, 12, 7), "https://nhandan.vn/vn-index-tang-nhe-khoi-luong-giao-dich-thap-post480813.html"),
    "AGR": (date(2009, 12, 10), "https://static2.vietstock.vn/data/HOSE/2010/BCTN/VN/AGR_BCTN_2010.pdf#page=6"),
    "ACB": (
        date(2020, 12, 9),
        "https://acb.com.vn/ve-chung-toi/hon-2-ty-co-phieu-acb-chinh-thuc-duoc-niem-yet-tren-san-hose",
    ),
}

MOC_DAU_HNX = {
    "VGS": (date(2008, 12, 4), "https://web.stockbiz.vn/Stocks/VGS/Snapshot.aspx"),
    "VCS": (date(2007, 12, 17), "https://www.gov.hnx.vn/vi-vn/cophieu-etfs/chi-tiet-chung-khoan-ny-vcs.html"),
    "TVD": (date(2011, 1, 11), "https://www.hnx.vn/vi-vn/cophieu-etfs/chi-tiet-chung-khoan-ny-TVD.html?_des_tab=1"),
    "TNG": (date(2007, 11, 22), "https://www.gov.hnx.vn/vi-vn/cophieu-etfs/chi-tiet-chung-khoan-ny-tng.html"),
    "SLS": (
        date(2012, 10, 16),
        "https://owa.hnx.vn/ftp/cims/2024/8_W5/000000014111974_31.08_SLS_BCTN_2023__2024_final_v2.pdf#page=21",
    ),
    "SHS": (date(2009, 6, 25), "https://shs.com.vn/ve-shs/chang-duong-phat-trien"),
    "PVS": (date(2007, 9, 20), "https://www.vp.hnx.vn/vi-vn/cophieu-etfs/chi-tiet-chung-khoan-ny-pvs.html"),
    "PVC": (date(2007, 11, 15), "https://www.gov.hnx.vn/vi-vn/cophieu-etfs/chi-tiet-chung-khoan-ny-pvc.html"),
    "PVB": (date(2013, 12, 24), "https://cafef.vn/du-lieu/pvb-662838/pvb-2412-ngay-giao-dich-dau-tien-21599998-co-phieu-niem-yet.chn"),
    "NVB": (date(2010, 9, 13), "https://vneconomy.vn/ngay-139-co-phieu-navibank-chinh-thuc-giao-dich-tren-hnx.htm"),
    "NBC": (date(2006, 12, 27), "https://www.hnx.vn/vi-vn/m-tim-kiem-NBC.html"),
    "MBS": (date(2016, 3, 28), "https://www.mbs.com.vn/mbs-chinh-thuc-niem-yet-tren-hnx-ngay-28-03-2016/"),
    "LAS": (date(2012, 3, 1), "https://www.gov.hnx.vn/vi-vn/cophieu-etfs/chi-tiet-chung-khoan-ny-las.html"),
    "L14": (
        date(2011, 9, 13),
        "https://cafef.vn/du-lieu/l14-649262/l14-1309-giao-dich-lan-dau-283-trieu-cp-gia-tham-chieu-11000-dcp.chn",
    ),
    "IDV": (
        date(2010, 6, 1),
        "https://cafef.vn/du-lieu/idv-641144/idv-162010-giao-dich-lan-dau-3528500-co-phieu-tren-hnx.chn",
    ),
    "IDC": (date(2019, 12, 10), "https://owa.hnx.vn/ftp/cims/2019/12_W1/000000008901724_1410tb_20191203_1.pdf#page=1"),
    "HUT": (
        date(2008, 4, 11),
        "https://cafef.vn/du-lieu/hut-736202/hut-1142008-chinh-thuc-giao-dich-lan-dau-55-trieu-co-phieu-hut.chn",
    ),
    "HLD": (
        date(2013, 3, 26),
        "https://www.hud.com.vn/tin-tuc/cong-ty-cp-hudland-chinh-thuc-niem-yet-giao-dich-tai-so-giao-dich-chung-khoan-ha-noi-1282.html",
    ),
    "DTD": (
        date(2017, 11, 16),
        "https://nmquan.vn/data/ma/DTD/cong-bo/203624462-ngay-16-11-2017-ngay-giao-dich-dau-tien-co-phieu-niem-yet-cua-ctcp-dau-tu-phat-t",
    ),
    "CEO": (date(2014, 9, 29), "https://ceogroup.com.vn/sang-299-co-phieu-ceo-chinh-thuc-chao-san-hnx/"),
    "CAP": (date(2008, 1, 9), "https://hnx.vn/cophieu-etfs/chi-tiet-chung-khoan-ny-cap.html"),
    "BVS": (date(2006, 12, 18), "https://www.hnx.vn/vi-vn/cophieu-etfs/chi-tiet-chung-khoan-ny-bvs.html"),
    "BAB": (date(2021, 3, 3), "https://hnx.vn/vi-vn/chi-tiet-tin-60011168-0.html"),
}

KHOANG_NIEM_YET_DA_RASOAT = {
    ma: ((san, dau, NGAY_DOI_CHIEU, (nguon_dau, NGUON_CUOI_KY)),)
    for san, cac_moc in (("HOSE", MOC_DAU_HOSE), ("HNX", MOC_DAU_HNX))
    for ma, (dau, nguon_dau) in cac_moc.items()
}
KHOANG_NIEM_YET_DA_RASOAT["TC6"] = ((
    "HNX",
    date(2008, 6, 26),
    date(2024, 6, 24),
    (
        "https://cafef1.mediacdn.vn/download/030625/"
        "hnx-ban-cong-bo-thong-tin-cua-ctcp-than-eo-nai-coc-sau-tkv-td6-0-60021117.pdf#page=17",
        "https://www.phs.vn/tin-tuc/tc6-ngay-dang-ky-cuoi-cung-hoan-doi-co-phieu-cong-ty-co-phan-"
        "than-coc-sau-vinacomin-thanh-co-phieu-cua-cong-ty-hop-nhat-la-cong-ty-co-phan-than-deo-"
        "nai-coc-sau-tkv/6185063",
    ),
),)
KHOANG_NIEM_YET_DA_RASOAT["PAN"] += ((
    "HNX",
    date(2021, 4, 16),
    date(2021, 8, 27),
    (
        "https://thepangroup.vn/thong-bao-ve-ngay-dau-tien-giao-dich-cua-co-phieu-pan-tren-san-hnx-2843.htm",
        "https://thepangroup.vn/thong-bao-ve-ngay-giao-dich-cuoi-cung-cua-co-phieu-pan-tai-san-hnx-2929.htm",
    ),
),)
KHOANG_NIEM_YET_DA_RASOAT["HBC"] = ((
    "HOSE",
    date(2006, 12, 27),
    date(2024, 9, 5),
    (
        "https://www.phs.vn/tin-tuc/hbc-niem-yet-va-ngay-giao-dich-dau-tien/295202",
        "https://www.dnse.com.vn/hoc/tb-huy-niem-yet-giao-dich-ma-chung-khoan-hbc-ke-tu-ngay-06-09-2024",
    ),
),)
