"""
Nhóm C — đối soát các căn cứ pháp lý được viện dẫn.

BỐN VIỆC NHÓM NÀY LÀM
---------------------
  1. Văn bản viện dẫn đã bị bãi bỏ hoặc thay thế  → tra danh mục hieu_luc.yaml
  2. Viện dẫn đồng thời cả bản cũ lẫn bản thay thế nó
  3. Tên loại nói một đằng, số ký hiệu một nẻo
     ("Nghị định số 01/2011/TT-BNV" — dấu hiệu chép mẫu rồi sửa nửa vời)
  4. Ngày ghi trong văn bản lệch với ngày ban hành thật trong kho

RANH GIỚI TUYỆT ĐỐI KHÔNG ĐƯỢC VƯỢT
-----------------------------------
Máy KHÔNG tự kết luận một văn bản còn hay hết hiệu lực. Nhóm C chỉ báo khi
có bằng chứng DƯƠNG TÍNH lấy từ dữ liệu:

  - có mặt trong danh mục hết hiệu lực (kèm điều khoản đã bãi bỏ nó), hoặc
  - có mặt trong kho nhưng ngày hoặc loại không khớp.

Không tra ra thì IM LẶNG, không suy diễn. Lý do rất thực tế: kho hiện chỉ phủ
một khoảng thời gian hẹp, nên "không tìm thấy" gần như luôn có nghĩa là kho
thiếu, chứ không phải văn bản không tồn tại. Báo "không tìm thấy văn bản này"
trên một nghị định hoàn toàn có thật là loại báo sai tệ nhất — nó khiến người
dùng bỏ luôn công cụ.

Riêng một trường hợp thì im lặng là có hại: văn bản được viện dẫn nằm ĐÚNG
trong khoảng thời gian kho phủ mà vẫn không tra ra. Trường hợp đó báo ở mức
nhắc nhở, kèm cờ cần người xác nhận.
"""

from __future__ import annotations

from ..docs.components import CAN_CU, ThanhPhanNhanDien
from ..docs.docx_reader import TaiLieu
from ..kho.lich_su import chuan_hoa_so_ky_hieu
from ..kho.tra_cuu import (
    KhoTraCuu,
    TrichDan,
    boc_trich_dan,
    loai_khop_ky_hieu,
    nap_kho,
)
from ..models import Loi, MucDo, Nhom, ViTri
from ..rules.loader import nap_danh_muc_hieu_luc


def _cat_ngan(chuoi: str, do_dai: int = 110) -> str:
    chuoi = " ".join(chuoi.split())
    return chuoi if len(chuoi) <= do_dai else chuoi[: do_dai - 1] + "…"


def _ngay_viet(iso: str) -> str:
    """2020-03-05 -> 05/3/2020, theo lối ghi ngày của văn bản hành chính."""
    if not iso or len(iso) != 10:
        return iso
    nam, thang, ngay = iso.split("-")
    return f"{ngay}/{int(thang)}/{nam}"


class DoiSoatCanCu:
    def __init__(
        self,
        tai_lieu: TaiLieu,
        thanh_phan: dict[int, ThanhPhanNhanDien],
        kho: KhoTraCuu | None = None,
        danh_muc: dict | None = None,
    ):
        self.tai_lieu = tai_lieu
        self.thanh_phan = thanh_phan
        self.kho = kho if kho is not None else nap_kho()
        self.dm = danh_muc if danh_muc is not None else nap_danh_muc_hieu_luc()
        self.cac_loi: list[Loi] = []

        # Tra nhanh danh mục hết hiệu lực theo khóa đã chuẩn hóa
        self._het_hieu_luc = {
            chuan_hoa_so_ky_hieu(m["so_ky_hieu"]): m
            for m in self.dm.get("danh_muc", [])
            if m.get("so_ky_hieu")
        }

    # ------------------------------------------------------------------
    def chay(self) -> list[Loi]:
        cac_dong = [
            (chi_so, self.tai_lieu.cac_doan[chi_so].van_ban)
            for chi_so, nd in sorted(self.thanh_phan.items())
            if nd.ma_thanh_phan == CAN_CU
        ]
        if not cac_dong:
            return []

        da_boc: list[tuple[int, str, TrichDan]] = []
        for chi_so, dong in cac_dong:
            da_boc.append((chi_so, dong, boc_trich_dan(dong)))

        # Xét cặp mâu thuẫn TRƯỚC, vì thông báo của nó chứa nhiều thông tin
        # hơn hẳn thông báo "hết hiệu lực" đơn lẻ: nó nói luôn văn bản thay
        # thế đang nằm ngay trong phần căn cứ, chỉ việc bỏ dòng cũ đi.
        doan_da_bao_mau_thuan = self._kiem_cap_khong_di_cung_nhau(da_boc)

        for chi_so, dong, td in da_boc:
            if not td.du_de_tra_cuu:
                continue
            # Không báo hai lần trên cùng một dòng. Người dùng đếm số lỗi để
            # biết còn phải sửa bao nhiêu việc; một việc hiện thành hai dòng
            # là làm sai con số đó.
            if chi_so not in doan_da_bao_mau_thuan:
                self._kiem_het_hieu_luc(chi_so, dong, td)
            self._kiem_loai_khop_ky_hieu(chi_so, dong, td)
            self._kiem_theo_kho(chi_so, dong, td)

        return self.cac_loi

    def _them(self, **kwargs) -> None:
        kwargs.setdefault("nhom", Nhom.C_HIEU_LUC)
        self.cac_loi.append(Loi(**kwargs))

    # ------------------------------------------------------------------
    # 1. Viện dẫn văn bản đã hết hiệu lực
    # ------------------------------------------------------------------
    def _kiem_het_hieu_luc(self, chi_so: int, dong: str, td: TrichDan) -> None:
        muc = self._het_hieu_luc.get(td.khoa)
        if not muc:
            return

        da_kiem_chung = bool(muc.get("da_kiem_chung"))
        thay_the = muc.get("ten_van_ban_thay_the") or muc.get("bi_thay_the_boi")

        mo_ta = (
            f"{muc.get('ten_goi', td.so_ky_hieu)} đã hết hiệu lực"
            + (f" từ {_ngay_viet(muc['ngay_het_hieu_luc'])}"
               if muc.get("ngay_het_hieu_luc") else "")
            + "."
        )
        if thay_the:
            mo_ta += f" Văn bản thay thế: {thay_the}."

        if not da_kiem_chung:
            # Nói rõ đây là dữ liệu chưa được văn thư xác nhận. Giấu chuyện
            # này đi là trình bày dữ liệu chưa kiểm chứng như thể chắc chắn.
            mo_ta += (
                " (Thông tin này do hệ thống tra và ghi sẵn, văn thư của "
                "phường chưa xác nhận — đề nghị kiểm tra lại trước khi sửa.)"
            )

        self._them(
            ma="C.can_cu_het_hieu_luc",
            muc_do=MucDo.NGHIEM_TRONG if da_kiem_chung else MucDo.CAN_SUA,
            tieu_de="Căn cứ đã hết hiệu lực",
            mo_ta=mo_ta,
            goi_y=(
                f"Bỏ dòng căn cứ này và thay bằng {thay_the}."
                if thay_the
                else "Bỏ dòng căn cứ này hoặc thay bằng văn bản đang có hiệu lực."
            ),
            can_cu_quy_dinh=muc.get("can_cu_ket_luan", "Danh mục hiệu lực của đơn vị"),
            vi_tri=ViTri(
                chi_so_doan=chi_so,
                trich_doan=_cat_ngan(dong),
                ten_thanh_phan="Căn cứ pháp lý",
            ),
            gia_tri_hien_tai=td.so_ky_hieu,
            gia_tri_yeu_cau=muc.get("bi_thay_the_boi") or None,
            # Không bao giờ tự sửa: thay một căn cứ pháp lý là việc của người.
            tu_sua_duoc=False,
            can_nguoi_xac_nhan=not da_kiem_chung,
        )

    # ------------------------------------------------------------------
    # 2. Tên loại không khớp phần chữ trong số ký hiệu
    # ------------------------------------------------------------------
    def _kiem_loai_khop_ky_hieu(
        self, chi_so: int, dong: str, td: TrichDan
    ) -> None:
        if loai_khop_ky_hieu(td.ten_loai, td.so_ky_hieu) is not False:
            return

        self._them(
            ma="C.loai_lech_ky_hieu",
            muc_do=MucDo.NGHIEM_TRONG,
            tieu_de="Tên loại văn bản không khớp với số ký hiệu",
            mo_ta=(
                f"Dòng căn cứ ghi là “{td.ten_loai}” nhưng số ký hiệu "
                f"“{td.so_ky_hieu}” lại là của một loại văn bản khác. "
                "Thường gặp khi chép dòng căn cứ của mẫu cũ rồi sửa nửa vời — "
                "sửa tên loại mà quên sửa số, hoặc ngược lại."
            ),
            goi_y=(
                "Tra lại văn bản gốc để biết đúng tên loại và số ký hiệu, rồi "
                "sửa cho khớp nhau."
            ),
            can_cu_quy_dinh=(
                "Nghị định 30/2020/NĐ-CP, Điều 8 và Phụ lục I mục III — "
                "ký hiệu văn bản gồm chữ viết tắt tên loại và tên cơ quan"
            ),
            vi_tri=ViTri(
                chi_so_doan=chi_so,
                trich_doan=_cat_ngan(dong),
                ten_thanh_phan="Căn cứ pháp lý",
            ),
            gia_tri_hien_tai=f"{td.ten_loai} — {td.so_ky_hieu}",
            tu_sua_duoc=False,
        )

    # ------------------------------------------------------------------
    # 3. Đối chiếu với kho: ngày ban hành
    # ------------------------------------------------------------------
    def _kiem_theo_kho(self, chi_so: int, dong: str, td: TrichDan) -> None:
        kq = self.kho.tra(td)

        if kq.tim_thay and kq.ban_ghi is not None:
            vb = kq.ban_ghi
            if (
                td.ngay_trong_van_ban
                and vb.ngay_ban_hanh
                and td.ngay_trong_van_ban != vb.ngay_ban_hanh
            ):
                self._them(
                    ma="C.ngay_khong_khop",
                    muc_do=MucDo.CAN_SUA,
                    tieu_de="Ngày ban hành ghi trong căn cứ không khớp",
                    mo_ta=(
                        f"Văn bản ghi {td.so_ky_hieu} ban hành ngày "
                        f"{_ngay_viet(td.ngay_trong_van_ban)}, nhưng theo kho "
                        f"văn bản pháp luật thì ngày ban hành là "
                        f"{_ngay_viet(vb.ngay_ban_hanh)}."
                    ),
                    goi_y=f"Sửa ngày thành {_ngay_viet(vb.ngay_ban_hanh)}.",
                    can_cu_quy_dinh=(
                        f"Đối chiếu kho văn bản pháp luật, nguồn "
                        f"{vb.nguon or 'chưa ghi'}, thu thập ngày "
                        f"{vb.ngay_thu_thap or 'chưa ghi'}"
                    ),
                    vi_tri=ViTri(
                        chi_so_doan=chi_so,
                        trich_doan=_cat_ngan(dong),
                        ten_thanh_phan="Căn cứ pháp lý",
                    ),
                    gia_tri_hien_tai=_ngay_viet(td.ngay_trong_van_ban),
                    gia_tri_yeu_cau=_ngay_viet(vb.ngay_ban_hanh),
                    tu_sua_duoc=False,
                )
            return

        # Không tra ra. Chỉ lên tiếng khi văn bản lẽ ra PHẢI có trong kho —
        # tức là ngày ban hành nằm đúng trong khoảng kho đang phủ.
        if not kq.trong_pham_vi_kho or not td.la_quy_pham:
            return

        self._them(
            ma="C.khong_tra_duoc",
            muc_do=MucDo.NHAC_NHO,
            tieu_de="Chưa đối soát được căn cứ này",
            mo_ta=(
                f"Không tìm thấy {td.so_ky_hieu} trong kho văn bản pháp luật, "
                f"trong khi kho có phủ khoảng thời gian này "
                f"({_ngay_viet(self.kho.ngay_som_nhat)} – "
                f"{_ngay_viet(self.kho.ngay_muon_nhat)}). Có thể số ký hiệu ghi "
                "sai, cũng có thể kho còn thiếu."
            ),
            goi_y=(
                "Kiểm tra lại số ký hiệu và ngày ban hành trên bản gốc. "
                "Nếu căn cứ đúng, bấm “Báo nhầm” để ghi nhận kho còn thiếu."
            ),
            can_cu_quy_dinh=(
                f"Kho văn bản pháp luật của đơn vị — {self.kho.so_ban_ghi} văn bản"
            ),
            vi_tri=ViTri(
                chi_so_doan=chi_so,
                trich_doan=_cat_ngan(dong),
                ten_thanh_phan="Căn cứ pháp lý",
            ),
            gia_tri_hien_tai=td.so_ky_hieu,
            tu_sua_duoc=False,
            can_nguoi_xac_nhan=True,
        )

    # ------------------------------------------------------------------
    # 4. Viện dẫn cả bản cũ lẫn bản thay thế nó
    # ------------------------------------------------------------------
    def _kiem_cap_khong_di_cung_nhau(
        self, da_boc: list[tuple[int, str, TrichDan]]
    ) -> set[int]:
        """Trả về tập chỉ số đoạn đã báo, để không báo chồng ở bước sau."""
        co_mat = {
            td.khoa: (chi_so, dong)
            for chi_so, dong, td in da_boc
            if td.du_de_tra_cuu
        }
        da_bao: set[int] = set()

        for cap in self.dm.get("khong_di_cung_nhau", []):
            khoa_cu = chuan_hoa_so_ky_hieu(cap.get("cu", ""))
            khoa_moi = chuan_hoa_so_ky_hieu(cap.get("moi", ""))
            if khoa_cu not in co_mat or khoa_moi not in co_mat:
                continue

            chi_so_cu, dong_cu = co_mat[khoa_cu]
            da_bao.add(chi_so_cu)
            self._them(
                ma="C.can_cu_mau_thuan",
                muc_do=MucDo.NGHIEM_TRONG,
                tieu_de="Viện dẫn cả văn bản đã bị bãi bỏ lẫn văn bản thay thế nó",
                mo_ta=(
                    f"Phần căn cứ có cả {cap['cu']} và {cap['moi']}. "
                    + (cap.get("giai_thich") or "").strip()
                ),
                goi_y=f"Bỏ dòng căn cứ {cap['cu']}, giữ lại {cap['moi']}.",
                can_cu_quy_dinh=(
                    self._het_hieu_luc.get(khoa_cu, {}).get(
                        "can_cu_ket_luan", "Danh mục hiệu lực của đơn vị"
                    )
                ),
                vi_tri=ViTri(
                    chi_so_doan=chi_so_cu,
                    trich_doan=_cat_ngan(dong_cu),
                    ten_thanh_phan="Căn cứ pháp lý",
                ),
                gia_tri_hien_tai=cap["cu"],
                tu_sua_duoc=False,
            )

        return da_bao


def doi_soat_can_cu(
    tai_lieu: TaiLieu,
    thanh_phan: dict[int, ThanhPhanNhanDien],
    kho: KhoTraCuu | None = None,
    danh_muc: dict | None = None,
) -> list[Loi]:
    """Điểm vào của Nhóm C."""
    return DoiSoatCanCu(tai_lieu, thanh_phan, kho, danh_muc).chay()
