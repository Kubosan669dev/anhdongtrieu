"""
Kiểm tra số ký hiệu văn bản, cách ghi ngày tháng, và phần căn cứ pháp lý.

Đây là nhóm bắt được những lỗi mà bộ kiểm tra chính tả của Word không bao giờ
thấy — lỗi nghiệp vụ. Toàn bộ chạy bằng mẫu nhận dạng và bảng tra, không dùng
mô hình ngôn ngữ.

Bốn loại lỗi chính:
  1. Cấu trúc số ký hiệu sai (Nghị định 30, Điều 8 và Phụ lục I mục III)
  2. Trộn nhiều kiểu ghi ngày trong cùng một văn bản, thiếu số 0 đứng trước
  3. Căn cứ không xếp theo thang bậc hiệu lực pháp lý
  4. Đưa thứ không phải văn bản quy phạm pháp luật vào phần căn cứ
"""

from __future__ import annotations

import functools
import re

from ..docs.components import CAN_CU, SO_KY_HIEU, ThanhPhanNhanDien
from ..docs.docx_reader import TaiLieu
from ..kho.lich_su import DONG_TU, gop_dong_tu, tim_dong_tu
from ..models import Loi, MucDo, Nhom, ViTri
from ..rules.loader import BoQuyTac

MUC_DO_TU_CHUOI = {
    "nghiêm trọng": MucDo.NGHIEM_TRONG,
    "cần sửa": MucDo.CAN_SUA,
    "nhắc nhở": MucDo.NHAC_NHO,
}

MAU_LAY_KY_HIEU = re.compile(r"S[ốô]\s*:?\s*([^\s,;]+)", re.IGNORECASE)


@functools.lru_cache(maxsize=512)
def mau_cum_tu(cum: str) -> re.Pattern:
    """
    Mẫu tìm một cụm từ với ranh giới từ ở hai đầu.

    Bắt buộc phải có ranh giới, nếu không thì "căn cư" khớp nhầm vào bên trong
    "căn cước công dân" và hệ thống báo lỗi chính tả trên một từ hoàn toàn đúng.
    Đây là lỗi từng gặp thật khi chạy thử.
    """
    return re.compile(rf"\b{re.escape(cum)}\b", re.IGNORECASE)


def _cat_ngan(chuoi: str, do_dai: int = 110) -> str:
    chuoi = " ".join(chuoi.split())
    return chuoi if len(chuoi) <= do_dai else chuoi[: do_dai - 1] + "…"


class KiemTraSoKyHieuVaCanCu:
    def __init__(
        self,
        tai_lieu: TaiLieu,
        thanh_phan: dict[int, ThanhPhanNhanDien],
        quy_tac: BoQuyTac,
        cau_hinh_don_vi: dict | None = None,
    ):
        self.tai_lieu = tai_lieu
        self.thanh_phan = thanh_phan
        self.qt = quy_tac
        self.don_vi = cau_hinh_don_vi or {}
        self.cac_loi: list[Loi] = []
        self.nguon = quy_tac.ten_quy_dinh

    def chay(self) -> list[Loi]:
        self._kiem_tra_so_ky_hieu()
        self._kiem_tra_ky_tu_la()
        self._kiem_tra_ngay_thang()
        self._kiem_tra_phan_can_cu()
        self._kiem_tra_don_vi_khac()
        self._kiem_tra_co_quan_da_giai_the()
        self._kiem_tra_cum_tu_co_dinh()
        return self.cac_loi

    def _them(self, **kwargs) -> None:
        kwargs.setdefault("nhom", Nhom.A_THE_THUC)
        self.cac_loi.append(Loi(**kwargs))

    # ------------------------------------------------------------------
    # 1. Cấu trúc số và ký hiệu văn bản
    # ------------------------------------------------------------------
    def _kiem_tra_so_ky_hieu(self) -> None:
        cf = self.qt.so_ky_hieu
        chi_so_doan = None
        ky_hieu = None

        for chi_so, nd in self.thanh_phan.items():
            if nd.ma_thanh_phan == SO_KY_HIEU:
                doan = self.tai_lieu.cac_doan[chi_so]
                khop = MAU_LAY_KY_HIEU.search(doan.van_ban)
                if khop:
                    ky_hieu = khop.group(1).strip().rstrip(".,;")
                    chi_so_doan = chi_so
                break

        if not ky_hieu:
            return

        # Gộp ký tự Kirin/Hy Lạp về Latin TRƯỚC khi soi cấu trúc.
        #
        # Không làm thế thì "15/TTr-UBND" có một chữ B là Kirin sẽ bị báo
        # "không khớp cấu trúc nào được quy định" — một lỗi nghiêm trọng mà
        # người dùng nhìn màn hình thấy hoàn toàn vô lý, vì chuỗi trông đúng y.
        # Chuyện ký tự lạ đã có quy tắc KY_TU_LA báo riêng và nói rõ nguyên do.
        ky_hieu = gop_dong_tu(ky_hieu)

        vi_tri = ViTri(
            chi_so_doan=chi_so_doan,
            trich_doan=ky_hieu,
            ten_thanh_phan="Số, ký hiệu văn bản",
        )
        can_cu = f"{self.nguon}, Điều 8 và Phụ lục I mục III"

        # Dò các lỗi thường gặp trước, vì chúng cho thông báo cụ thể hơn
        for loi_mau in cf.get("loi_thuong_gap", []):
            if re.match(loi_mau["mau"], ky_hieu):
                self._them(
                    ma=f"A.so_ky_hieu.{loi_mau['ma']}",
                    muc_do=MUC_DO_TU_CHUOI.get(
                        loi_mau.get("muc_do", "cần sửa"), MucDo.CAN_SUA
                    ),
                    tieu_de="Số, ký hiệu văn bản sai cấu trúc",
                    mo_ta=f"{loi_mau['thong_bao']}: “{ky_hieu}”.",
                    goi_y=loi_mau.get("goi_y"),
                    can_cu_quy_dinh=can_cu,
                    vi_tri=vi_tri,
                    gia_tri_hien_tai=ky_hieu,
                )
                return

        # Không khớp lỗi cụ thể nào thì đối chiếu với ba cấu trúc hợp lệ
        cac_mau_hop_le = [
            cf.get("quy_pham_phap_luat", {}).get("mau"),
            cf.get("hanh_chinh", {}).get("mau"),
            cf.get("cong_van", {}).get("mau"),
        ]
        if any(m and re.match(m, ky_hieu) for m in cac_mau_hop_le):
            return

        vi_du = ", ".join(
            cf.get("hanh_chinh", {}).get("vi_du_dung", ["15/TTr-UBND"])
        )
        self._them(
            ma="A.so_ky_hieu.khong_dung_mau",
            muc_do=MucDo.NGHIEM_TRONG,
            tieu_de="Số, ký hiệu văn bản không đúng cấu trúc quy định",
            mo_ta=(
                f"Ký hiệu “{ky_hieu}” không khớp với cấu trúc nào được quy định. "
                f"Văn bản hành chính dùng dạng số/tên loại-cơ quan; "
                f"văn bản quy phạm pháp luật dùng dạng số/năm/tên loại-cơ quan."
            ),
            goi_y=f"Ví dụ đúng với văn bản hành chính: {vi_du}.",
            can_cu_quy_dinh=can_cu,
            vi_tri=vi_tri,
            gia_tri_hien_tai=ky_hieu,
        )

    # ------------------------------------------------------------------
    # 1b. Ký tự nhìn giống chữ Việt nhưng thuộc bảng chữ khác
    # ------------------------------------------------------------------
    def _kiem_tra_ky_tu_la(self) -> None:
        """
        Bắt ký tự Kirin / Hy Lạp trà trộn trong chữ Latin.

        VÌ SAO CÓ QUY TẮC NÀY. Khi thu thập 240 nghị định từ chính cổng
        vanban.chinhphu.vn, 14 văn bản (6%) có số ký hiệu chứa ký tự Kirin:
        "184/2026/NĐ-CР" với chữ P là U+0420 chứ không phải U+0050.

        Người soạn chép số ký hiệu từ trang mạng vào văn bản của mình là mang
        theo luôn ký tự đó. Hậu quả không nhìn thấy được: tra cứu trượt, tìm
        kiếm trong kho lưu trữ không ra, phần mềm một cửa không khớp hồ sơ.
        Trên màn hình thì mọi thứ vẫn đúng y như bình thường.

        Chỉ soi các thành phần mang mã định danh — số ký hiệu và căn cứ. Soi
        toàn văn sẽ báo nhầm tên riêng tiếng nước ngoài viết đúng chính tả.
        """
        ten_hien_thi = {
            SO_KY_HIEU: "Số, ký hiệu văn bản",
            CAN_CU: "Căn cứ pháp lý",
        }

        for chi_so, nd in self.thanh_phan.items():
            if nd.ma_thanh_phan not in ten_hien_thi:
                continue

            van_ban = self.tai_lieu.cac_doan[chi_so].van_ban
            phat_hien = tim_dong_tu(van_ban)
            if not phat_hien:
                continue

            # Gộp mô tả theo từng loại ký tự cho gọn, kèm số lần xuất hiện
            theo_ky_tu: dict[str, tuple[str, int]] = {}
            for _, ky_tu, ten in phat_hien:
                ten_cu, so_lan = theo_ky_tu.get(ky_tu, (ten, 0))
                theo_ky_tu[ky_tu] = (ten_cu, so_lan + 1)

            mo_ta_ky_tu = "; ".join(
                f"“{kt}” ({ten}, thay cho “{DONG_TU[kt]}”)"
                + (f" — {so_lan} lần" if so_lan > 1 else "")
                for kt, (ten, so_lan) in theo_ky_tu.items()
            )

            self._them(
                ma="KY_TU_LA",
                muc_do=MucDo.CAN_SUA,
                tieu_de="Có ký tự thuộc bảng chữ khác lẫn trong văn bản",
                mo_ta=(
                    f"Đoạn này chứa ký tự không phải chữ Latin: {mo_ta_ky_tu}. "
                    "Nhìn trên màn hình không phân biệt được, nhưng máy tính "
                    "coi đây là chữ hoàn toàn khác. Số ký hiệu chứa ký tự lạ "
                    "sẽ không tra cứu ra khi tìm trong kho lưu trữ."
                ),
                goi_y=(
                    "Xóa và gõ lại đoạn này bằng bàn phím thay vì chép từ "
                    "trang mạng hoặc từ văn bản khác."
                ),
                can_cu_quy_dinh=(
                    "Nghị định 30/2020/NĐ-CP, Phụ lục I — văn bản hành chính "
                    "dùng bộ mã ký tự tiếng Việt Unicode theo TCVN 6909:2001"
                ),
                vi_tri=ViTri(
                    chi_so_doan=chi_so,
                    trich_doan=_cat_ngan(van_ban),
                    ten_thanh_phan=ten_hien_thi[nd.ma_thanh_phan],
                ),
                gia_tri_hien_tai=_cat_ngan(van_ban, 60),
                gia_tri_yeu_cau=_cat_ngan(gop_dong_tu(van_ban), 60),
                tu_sua_duoc=True,
            )

    # ------------------------------------------------------------------
    # 2. Cách ghi ngày tháng
    # ------------------------------------------------------------------
    def _kiem_tra_ngay_thang(self) -> None:
        cf = self.qt.ngay_thang
        cac_kieu = cf.get("cac_kieu_nhan_dien", {})
        mau_day_du = cac_kieu.get("day_du")
        mau_rut_gon = cac_kieu.get("rut_gon")
        if not mau_day_du or not mau_rut_gon:
            return

        toan_van = self.tai_lieu.toan_van
        co_day_du = re.search(mau_day_du, toan_van, re.IGNORECASE)
        co_rut_gon = re.search(mau_rut_gon, toan_van, re.IGNORECASE)

        # --- Trộn hai kiểu ghi ngày ---
        if cf.get("cam_tron_kieu") and co_day_du and co_rut_gon:
            self._them(
                ma="A.ngay_thang.tron_kieu",
                muc_do=MucDo.CAN_SUA,
                tieu_de="Trộn nhiều kiểu ghi ngày trong cùng văn bản",
                mo_ta=(
                    f"Văn bản dùng cả dạng đầy đủ (“{co_day_du.group(0)}”) "
                    f"lẫn dạng rút gọn (“{co_rut_gon.group(0)}”). "
                    f"Trong một văn bản phải thống nhất một kiểu."
                ),
                goi_y=(
                    "Chọn một kiểu và dùng nhất quán. Phần địa danh, ngày tháng "
                    "ở đầu văn bản luôn ghi dạng đầy đủ: "
                    "ngày ... tháng ... năm ..."
                ),
                can_cu_quy_dinh=f"{self.nguon}, Phụ lục I mục IV.4",
            )

        # --- Thiếu số 0 đứng trước ---
        bat_buoc = cf.get("bat_buoc_so_0_dau", {})
        nguong_ngay = bat_buoc.get("ngay_nho_hon", 10)
        nguong_thang = bat_buoc.get("thang_nho_hon", 3)

        cac_vi_pham: list[str] = []
        for khop in re.finditer(mau_day_du, toan_van, re.IGNORECASE):
            ngay_txt, thang_txt = khop.group(1), khop.group(2)
            loi_ngay = int(ngay_txt) < nguong_ngay and not ngay_txt.startswith("0")
            loi_thang = (
                int(thang_txt) < nguong_thang and not thang_txt.startswith("0")
            )
            if loi_ngay or loi_thang:
                cac_vi_pham.append(khop.group(0))

        if cac_vi_pham:
            self._them(
                ma="A.ngay_thang.thieu_so_0",
                muc_do=MucDo.NHAC_NHO,
                tieu_de="Thiếu số 0 đứng trước ngày hoặc tháng",
                mo_ta=(
                    f"Ngày nhỏ hơn {nguong_ngay} và tháng nhỏ hơn {nguong_thang} "
                    f"phải thêm số 0 phía trước. Chỗ cần sửa: "
                    f"{'; '.join(cac_vi_pham[:3])}"
                    f"{' và các chỗ khác' if len(cac_vi_pham) > 3 else ''}."
                ),
                goi_y="Ví dụ: ngày 05 tháng 3 năm 2026 thay cho ngày 5 tháng 3 năm 2026.",
                can_cu_quy_dinh=f"{self.nguon}, Phụ lục I mục IV.4",
            )

    # ------------------------------------------------------------------
    # 3. Phần căn cứ pháp lý
    # ------------------------------------------------------------------
    def _kiem_tra_phan_can_cu(self) -> None:
        cac_can_cu = [
            (chi_so, self.tai_lieu.cac_doan[chi_so])
            for chi_so, nd in sorted(self.thanh_phan.items())
            if nd.ma_thanh_phan == CAN_CU
        ]
        if not cac_can_cu:
            return

        self._kiem_tra_thu_tu_can_cu(cac_can_cu)
        self._kiem_tra_thu_khong_phai_can_cu(cac_can_cu)

    def _bac_cua_can_cu(self, noi_dung: str) -> int | None:
        """Xác định bậc hiệu lực của một dòng căn cứ. Số nhỏ = hiệu lực cao."""
        thap_nhat = None
        for muc in self.qt.thang_bac_can_cu:
            for dau_hieu in muc.get("nhan_dien", []):
                if dau_hieu.lower() in noi_dung.lower():
                    bac = muc["bac"]
                    if thap_nhat is None or bac < thap_nhat:
                        thap_nhat = bac
        return thap_nhat

    def _kiem_tra_thu_tu_can_cu(self, cac_can_cu: list) -> None:
        day_bac: list[tuple[int, int, str]] = []
        for chi_so, doan in cac_can_cu:
            bac = self._bac_cua_can_cu(doan.van_ban)
            if bac is not None:
                day_bac.append((chi_so, bac, doan.van_ban))

        if len(day_bac) < 2:
            return

        for i in range(len(day_bac) - 1):
            _, bac_truoc, _ = day_bac[i]
            chi_so_sau, bac_sau, van_ban_sau = day_bac[i + 1]
            if bac_sau >= bac_truoc:
                continue

            ten_truoc = self._ten_bac(bac_truoc)
            ten_sau = self._ten_bac(bac_sau)
            self._them(
                ma="A.can_cu.sai_thu_tu",
                muc_do=MucDo.CAN_SUA,
                tieu_de="Căn cứ không xếp theo thang bậc hiệu lực pháp lý",
                mo_ta=(
                    f"Dòng căn cứ này thuộc nhóm “{ten_sau}” nhưng lại đặt sau "
                    f"nhóm “{ten_truoc}” có hiệu lực thấp hơn. "
                    f"Các căn cứ phải xếp từ văn bản có hiệu lực pháp lý cao "
                    f"xuống thấp."
                ),
                goi_y=(
                    "Thứ tự đúng: Hiến pháp → Luật → Nghị quyết Quốc hội → "
                    "Nghị định → Quyết định Thủ tướng → Thông tư → "
                    "Nghị quyết Hội đồng nhân dân tỉnh → "
                    "Quyết định Ủy ban nhân dân tỉnh."
                ),
                can_cu_quy_dinh=(
                    "Luật Ban hành văn bản quy phạm pháp luật — "
                    "thứ bậc hiệu lực pháp lý"
                ),
                vi_tri=ViTri(
                    chi_so_doan=chi_so_sau,
                    trich_doan=_cat_ngan(van_ban_sau),
                    ten_thanh_phan="Căn cứ pháp lý",
                ),
            )
            # Chỉ báo một lần cho toàn khối căn cứ, tránh nhiễu
            return

    def _ten_bac(self, bac: int) -> str:
        for muc in self.qt.thang_bac_can_cu:
            if muc["bac"] == bac:
                return muc["ten"]
        return f"bậc {bac}"

    def _kiem_tra_thu_khong_phai_can_cu(self, cac_can_cu: list) -> None:
        for chi_so, doan in cac_can_cu:
            noi_dung_thuong = doan.van_ban.lower()
            for muc in self.qt.khong_phai_can_cu:
                tu_khoa = muc["tu_khoa"].lower()
                if tu_khoa not in noi_dung_thuong:
                    continue
                self._them(
                    ma="A.can_cu.khong_phai_van_ban_phap_luat",
                    muc_do=MUC_DO_TU_CHUOI.get(
                        muc.get("muc_do", "cần sửa"), MucDo.CAN_SUA
                    ),
                    tieu_de="Nội dung không phải căn cứ pháp lý",
                    mo_ta=muc["thong_bao"],
                    goi_y=muc.get("goi_y"),
                    can_cu_quy_dinh=(
                        "Luật Ban hành văn bản quy phạm pháp luật — "
                        "phạm vi văn bản quy phạm pháp luật"
                    ),
                    vi_tri=ViTri(
                        chi_so_doan=chi_so,
                        trich_doan=_cat_ngan(doan.van_ban),
                        ten_thanh_phan="Căn cứ pháp lý",
                    ),
                )
                break

    # ------------------------------------------------------------------
    # 4. Tên đơn vị khác lọt vào do sao chép mẫu
    # ------------------------------------------------------------------
    def _kiem_tra_don_vi_khac(self) -> None:
        cf = self.don_vi.get("canh_bao_don_vi_khac", {})
        if not cf.get("bat"):
            return

        ten_minh = (
            self.don_vi.get("don_vi_su_dung", {}).get("ten_ngan", "").lower()
        )
        muc_do = MUC_DO_TU_CHUOI.get(
            cf.get("muc_do", "nghiêm trọng"), MucDo.NGHIEM_TRONG
        )

        for chi_so, doan in enumerate(self.tai_lieu.cac_doan):
            if doan.la_dong_trong:
                continue
            noi_dung_thuong = doan.van_ban.lower()

            for ten_khac in cf.get("danh_sach_phuong_xa", []):
                ten_khac_thuong = ten_khac.lower()
                if ten_khac_thuong == ten_minh:
                    continue
                if ten_khac_thuong not in noi_dung_thuong:
                    continue

                self._them(
                    ma="A.don_vi_khac",
                    muc_do=muc_do,
                    tieu_de=f"Văn bản nhắc tới đơn vị khác: {ten_khac}",
                    mo_ta=(
                        f"Văn bản của {self.don_vi.get('don_vi_su_dung', {}).get('ten_ngan', 'đơn vị')} "
                        f"nhưng lại nhắc tới “{ten_khac}”. Trường hợp phổ biến "
                        f"nhất là sao chép mẫu của đơn vị khác mà quên sửa tên."
                    ),
                    goi_y=(
                        f"Kiểm tra lại: nếu đây là do sao chép mẫu thì sửa "
                        f"thành {self.don_vi.get('don_vi_su_dung', {}).get('ten_ngan', '')}. "
                        f"Nếu thực sự cần viện dẫn văn bản của đơn vị khác "
                        f"thì bỏ qua cảnh báo này."
                    ),
                    can_cu_quy_dinh="Kiểm tra nội bộ của đơn vị",
                    vi_tri=ViTri(
                        chi_so_doan=chi_so,
                        trich_doan=_cat_ngan(doan.van_ban),
                    ),
                    can_nguoi_xac_nhan=True,
                )
                break

    # ------------------------------------------------------------------
    # 5. Cơ quan đã giải thể sau sắp xếp bộ máy 2 cấp
    # ------------------------------------------------------------------
    def _kiem_tra_co_quan_da_giai_the(self) -> None:
        danh_sach = self.don_vi.get("co_quan_da_thay_doi", [])
        if not danh_sach:
            return

        da_bao: set[str] = set()

        for chi_so, doan in enumerate(self.tai_lieu.cac_doan):
            if doan.la_dong_trong:
                continue
            noi_dung_thuong = doan.van_ban.lower()

            for co_quan in danh_sach:
                cac_ten = [co_quan["ten_cu"]]
                if co_quan.get("viet_tat_cu"):
                    cac_ten.append(co_quan["viet_tat_cu"])

                khop = next(
                    (t for t in cac_ten if t.lower() in noi_dung_thuong), None
                )
                if not khop or co_quan["ten_cu"] in da_bao:
                    continue

                da_bao.add(co_quan["ten_cu"])
                self._them(
                    ma="A.co_quan_da_giai_the",
                    muc_do=MUC_DO_TU_CHUOI.get(
                        co_quan.get("muc_do", "nghiêm trọng"),
                        MucDo.NGHIEM_TRONG,
                    ),
                    tieu_de=f"Viện dẫn cơ quan {co_quan['tinh_trang']}",
                    mo_ta=(
                        f"Văn bản nhắc tới “{co_quan['ten_cu']}” — cơ quan này "
                        f"{co_quan['tinh_trang']} từ ngày "
                        f"{self._doi_ngay(co_quan.get('tu_ngay'))}."
                    ),
                    goi_y=f"Thay bằng: {co_quan.get('thay_the_bang', '')}.",
                    can_cu_quy_dinh=co_quan.get(
                        "can_cu", "Sắp xếp tổ chức bộ máy"
                    ),
                    vi_tri=ViTri(
                        chi_so_doan=chi_so,
                        trich_doan=_cat_ngan(doan.van_ban),
                    ),
                )
                break

    @staticmethod
    def _doi_ngay(iso: str | None) -> str:
        if not iso:
            return "không rõ"
        try:
            nam, thang, ngay = iso.split("-")
            return f"{ngay}/{thang}/{nam}"
        except ValueError:
            return iso

    # ------------------------------------------------------------------
    # 6. Cụm từ cố định viết sai
    # ------------------------------------------------------------------
    def _kiem_tra_cum_tu_co_dinh(self) -> None:
        for chi_so, doan in enumerate(self.tai_lieu.cac_doan):
            if doan.la_dong_trong:
                continue
            van_ban = doan.van_ban

            for muc in self.qt.cum_tu_co_dinh:
                sai = muc.get("sai")
                dung = muc.get("dung")
                if not sai or not muc.get("muc_do"):
                    continue

                so_lan_sai = len(mau_cum_tu(sai).findall(van_ban))
                if not so_lan_sai:
                    continue

                # Trường hợp chuỗi sai là một phần của chuỗi đúng — ví dụ
                # thiếu dấu ở cuối từ. Khi đó tìm thấy chuỗi sai chưa chắc là
                # lỗi, vì nó có thể nằm bên trong chuỗi đã viết đúng.
                # Ngược lại, với lỗi thừa từ ("kính đề nghị quý cấp" thừa so
                # với "kính đề nghị") thì chuỗi đúng NẰM TRONG chuỗi sai,
                # và đó luôn là lỗi thật — không được bỏ qua.
                if dung and sai != dung and sai.lower() in dung.lower():
                    if so_lan_sai <= len(mau_cum_tu(dung).findall(van_ban)):
                        continue

                self._them(
                    nhom=Nhom.B_CHINH_TA,
                    ma="B.cum_tu_co_dinh",
                    muc_do=MUC_DO_TU_CHUOI.get(muc["muc_do"], MucDo.NHAC_NHO),
                    tieu_de=f"Nên sửa “{sai}” thành “{dung}”",
                    mo_ta=muc.get("ly_do") or "Cụm từ chưa đúng chuẩn.",
                    goi_y=f"Sửa thành: {dung}",
                    can_cu_quy_dinh="Từ điển cụm từ hành chính của đơn vị",
                    vi_tri=ViTri(
                        chi_so_doan=chi_so,
                        trich_doan=_cat_ngan(doan.van_ban),
                    ),
                )


def kiem_tra_so_ky_hieu_va_can_cu(
    tai_lieu: TaiLieu,
    thanh_phan: dict[int, ThanhPhanNhanDien],
    quy_tac: BoQuyTac,
    cau_hinh_don_vi: dict | None = None,
) -> list[Loi]:
    return KiemTraSoKyHieuVaCanCu(
        tai_lieu, thanh_phan, quy_tac, cau_hinh_don_vi
    ).chay()
