"""
Nhóm D — căn cứ pháp lý còn thiếu.

HAI TẦNG, MỨC CHẮC CHẮN KHÁC HẲN NHAU
-------------------------------------
Tầng 1 — theo loại văn bản. Suy ra được từ cấu trúc bắt buộc của loại văn
bản đó, nên báo ở mức "cần sửa" hoặc "nghiêm trọng":

  * Quyết định không có dòng "Căn cứ..." nào  → sai cấu trúc
  * Quyết định thiếu căn cứ về thẩm quyền     → không dẫn được quyền ký
  * Quyết định thiếu dòng "Theo đề nghị của"  → không rõ ai tham mưu

Tầng 2 — theo lĩnh vực. Đây là GỢI Ý nghiệp vụ, không phải quy định. Văn bản
nói về đất đai thì thường viện dẫn Luật Đất đai. "Thường" chứ không phải
"phải". Vì vậy tầng 2 luôn báo ở mức nhắc nhở kèm cờ cần người xác nhận.

RANH GIỚI TUYỆT ĐỐI KHÔNG ĐƯỢC VƯỢT
-----------------------------------
    THIẾU TRONG BẢNG GỢI Ý  ≠  VĂN BẢN SAI.

Máy không đọc được ý định của người soạn. Một tờ trình nhắc tới đất đai
nhưng chỉ xin kinh phí đo đạc thì không cần viện dẫn Luật Đất đai chút nào.
Nhóm D nói "cân nhắc xem có thiếu không", không bao giờ nói "thiếu".

Sai lầm nguy hiểm nhất của nhóm này không phải bỏ sót mà là NHẮC QUÁ NHIỀU.
Người dùng thấy một loạt gợi ý sai trên văn bản họ biết chắc là đúng thì lần
sau họ bỏ qua luôn cả cảnh báo thật. Ba chốt chặn chống chuyện đó:

  1. Phải đủ số từ khóa khác nhau mới coi là thuộc lĩnh vực (mặc định 2).
  2. Chỉ gợi ý văn bản CHƯA được viện dẫn ở đâu trong phần căn cứ.
  3. Cả văn bản chỉ nhắc tối đa `so_goi_y_toi_da` dòng, ưu tiên lĩnh vực
     khớp mạnh nhất.

Không có phần căn cứ nào và cũng không phải loại bắt buộc có căn cứ thì im
lặng hoàn toàn — báo cáo, biên bản, giấy mời vốn không dùng chuỗi căn cứ.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..docs.components import CAN_CU, TEN_LOAI, TRICH_YEU, ThanhPhanNhanDien, chuan_hoa
from ..docs.docx_reader import TaiLieu
from ..kho.lich_su import chuan_hoa_so_ky_hieu, gop_dong_tu
from ..models import Loi, MucDo, Nhom, ViTri

MUC_DO_TU_CHUOI = {
    "nghiêm trọng": MucDo.NGHIEM_TRONG,
    "cần sửa": MucDo.CAN_SUA,
    "nhắc nhở": MucDo.NHAC_NHO,
}

CAN_CU_QUY_DINH_CAU_TRUC = (
    "Nghị định 30/2020/NĐ-CP, Phụ lục I mục II và Phụ lục III — "
    "bố cục của quyết định cá biệt"
)

# Số ký hiệu dạng 31/2024/QH15 hoặc 30/2020/NĐ-CP, dùng để biết trong phần
# căn cứ đã có mặt những văn bản nào.
MAU_KY_HIEU = re.compile(r"\b\d{1,4}\s*/\s*(?:19|20)\d{2}\s*/\s*[A-ZĐ][\w\-\.]*", re.UNICODE)


def _cat_ngan(chuoi: str, do_dai: int = 110) -> str:
    chuoi = " ".join(chuoi.split())
    return chuoi if len(chuoi) <= do_dai else chuoi[: do_dai - 1] + "…"


def _khong_dau_thuong(chuoi: str) -> str:
    """Bỏ dấu, gom khoảng trắng, viết thường — để so khớp từ khóa cho rộng."""
    return chuan_hoa(gop_dong_tu(chuoi)).lower()


@dataclass
class _LinhVucKhop:
    ma: str
    ten: str
    tu_khoa_trung: list[str]
    can_cu_thieu: list[dict]

    @property
    def do_manh(self) -> int:
        return len(self.tu_khoa_trung)


class KiemTraCanCuThieu:
    def __init__(
        self,
        tai_lieu: TaiLieu,
        thanh_phan: dict[int, ThanhPhanNhanDien],
        bang: dict,
    ):
        self.tai_lieu = tai_lieu
        self.thanh_phan = thanh_phan
        self.bang = bang
        self.cac_loi: list[Loi] = []

        self.cac_dong_can_cu: list[tuple[int, str]] = [
            (chi_so, tai_lieu.cac_doan[chi_so].van_ban.strip())
            for chi_so, nd in sorted(thanh_phan.items())
            if nd.ma_thanh_phan == CAN_CU
        ]
        # Gộp toàn bộ phần căn cứ lại một lần, hai dạng: nguyên văn để tìm
        # theo số ký hiệu, và bản bỏ dấu để tìm theo tên.
        self._can_cu_nguyen_van = " ".join(d for _, d in self.cac_dong_can_cu)
        self._can_cu_khong_dau = _khong_dau_thuong(self._can_cu_nguyen_van)
        self._khoa_da_vien_dan = {
            chuan_hoa_so_ky_hieu(m.group(0))
            for m in MAU_KY_HIEU.finditer(self._can_cu_nguyen_van)
        }

        self.ten_loai = self._doc_ten_loai()
        self.chi_so_neo = self._chon_chi_so_neo()

    # ------------------------------------------------------------------
    def _doc_ten_loai(self) -> str:
        for chi_so, nd in sorted(self.thanh_phan.items()):
            if nd.ma_thanh_phan == TEN_LOAI:
                return chuan_hoa(self.tai_lieu.cac_doan[chi_so].van_ban)
        return ""

    def _chon_chi_so_neo(self) -> int | None:
        """
        Chỗ để neo lỗi trên màn hình.

        Ưu tiên dòng căn cứ cuối cùng — thiếu căn cứ thì chỗ phải thêm vào
        nằm ngay sau đó. Không có dòng căn cứ nào thì neo vào dòng tên loại.
        """
        if self.cac_dong_can_cu:
            return self.cac_dong_can_cu[-1][0]
        for chi_so, nd in sorted(self.thanh_phan.items()):
            if nd.ma_thanh_phan == TEN_LOAI:
                return chi_so
        return None

    def _them(self, **kwargs) -> None:
        kwargs.setdefault("nhom", Nhom.D_CAN_CU_THIEU)
        # Không lỗi nào của nhóm D tự sửa được: thêm một căn cứ pháp lý là
        # quyết định nghiệp vụ, máy không có quyền viết hộ.
        kwargs.setdefault("tu_sua_duoc", False)
        self.cac_loi.append(Loi(**kwargs))

    # ------------------------------------------------------------------
    def chay(self) -> list[Loi]:
        quy_tac_loai = self._tim_quy_tac_theo_loai()
        if quy_tac_loai:
            self._kiem_theo_loai(quy_tac_loai)
        self._goi_y_theo_linh_vuc()
        return self.cac_loi

    # ------------------------------------------------------------------
    # TẦNG 1 — yêu cầu theo loại văn bản
    # ------------------------------------------------------------------
    def _tim_quy_tac_theo_loai(self) -> dict | None:
        if not self.ten_loai:
            return None
        for quy_tac in self.bang.get("theo_loai_van_ban", []):
            for ten in quy_tac.get("khop_ten_loai", []):
                if ten in self.ten_loai:
                    return quy_tac
        return None

    def _kiem_theo_loai(self, quy_tac: dict) -> None:
        ten_hien_thi = quy_tac.get("ten_hien_thi", "văn bản")

        if not self.cac_dong_can_cu:
            if not quy_tac.get("bat_buoc_co_phan_can_cu"):
                # Loại này không bắt buộc có căn cứ — không có thì thôi,
                # và cũng không xét tiếp các yêu cầu con làm gì.
                return
            self._them(
                ma="D.khong_co_phan_can_cu",
                muc_do=MUC_DO_TU_CHUOI.get(
                    quy_tac.get("muc_do_thieu_phan_can_cu", "nghiêm trọng"),
                    MucDo.NGHIEM_TRONG,
                ),
                tieu_de=f"{ten_hien_thi} không có phần căn cứ",
                mo_ta=(
                    f"Không tìm thấy dòng “Căn cứ ...” nào trong văn bản. "
                    f"{ten_hien_thi} bắt buộc phải mở đầu bằng chuỗi căn cứ, "
                    "nêu rõ dựa vào văn bản nào để ban hành."
                ),
                goi_y=(
                    "Bổ sung phần căn cứ ngay sau trích yếu, xếp theo thứ tự "
                    "từ văn bản có hiệu lực pháp lý cao xuống thấp."
                ),
                can_cu_quy_dinh=CAN_CU_QUY_DINH_CAU_TRUC,
                vi_tri=ViTri(
                    chi_so_doan=self.chi_so_neo, ten_thanh_phan="Căn cứ pháp lý"
                ),
            )
            return

        for yeu_cau in quy_tac.get("yeu_cau", []):
            if self._da_co_tu_khoa(yeu_cau.get("tu_khoa", [])):
                continue
            self._them(
                ma=f"D.thieu_{yeu_cau['ma']}",
                muc_do=MUC_DO_TU_CHUOI.get(
                    yeu_cau.get("muc_do", "nhắc nhở"), MucDo.NHAC_NHO
                ),
                tieu_de=f"Thiếu {yeu_cau['ten'].lower()}",
                mo_ta=(yeu_cau.get("giai_thich") or "").strip(),
                goi_y=(yeu_cau.get("goi_y") or "").strip() or None,
                can_cu_quy_dinh=CAN_CU_QUY_DINH_CAU_TRUC,
                vi_tri=ViTri(
                    chi_so_doan=self.chi_so_neo,
                    trich_doan=_cat_ngan(self.cac_dong_can_cu[-1][1]),
                    ten_thanh_phan="Căn cứ pháp lý",
                ),
                gia_tri_yeu_cau=yeu_cau["ten"],
            )

    def _da_co_tu_khoa(self, cac_tu_khoa: list[str]) -> bool:
        """
        Tìm trong TOÀN VĂN chứ không chỉ trong phần căn cứ.

        Lý do: dòng "Theo đề nghị của ..." rất hay bị bộ nhận diện thành phần
        xếp vào nội dung thay vì căn cứ, vì nó không bắt đầu bằng chữ "Căn cứ".
        Tìm hẹp ở đây sẽ đẻ ra báo nhầm trên chính những văn bản viết đúng.
        """
        toan_van = _khong_dau_thuong(self.tai_lieu.toan_van)
        return any(_khong_dau_thuong(tk) in toan_van for tk in cac_tu_khoa)

    # ------------------------------------------------------------------
    # TẦNG 2 — gợi ý theo lĩnh vực
    # ------------------------------------------------------------------
    def _goi_y_theo_linh_vuc(self) -> None:
        # Văn bản không có phần căn cứ nào thì không gợi ý gì cả. Báo cáo,
        # biên bản, giấy mời vốn không dùng chuỗi căn cứ — nhắc chúng thiếu
        # Luật Đất đai là báo sai kiểu ngớ ngẩn nhất.
        if not self.cac_dong_can_cu:
            return

        cac_khop = [
            kq
            for lv in self.bang.get("linh_vuc", [])
            if (kq := self._xet_linh_vuc(lv)) is not None
        ]
        if not cac_khop:
            return

        # Lĩnh vực khớp nhiều từ khóa nhất lên trước — nếu phải cắt bớt thì
        # cắt cái mơ hồ, giữ cái rõ ràng.
        cac_khop.sort(key=lambda k: k.do_manh, reverse=True)
        con_lai = int(self.bang.get("thong_tin", {}).get("so_goi_y_toi_da", 3))

        for khop in cac_khop:
            for muc in khop.can_cu_thieu:
                if con_lai <= 0:
                    return
                con_lai -= 1
                self._bao_goi_y(khop, muc)

    def _xet_linh_vuc(self, lv: dict) -> _LinhVucKhop | None:
        nguong = int(lv.get("so_tu_khoa_toi_thieu", 2))
        trich_yeu = _khong_dau_thuong(self._doc_trich_yeu())
        toan_van = _khong_dau_thuong(self.tai_lieu.toan_van)

        trung: list[str] = []
        trung_trong_trich_yeu = False
        for tk in lv.get("tu_khoa", []):
            tk_sach = _khong_dau_thuong(tk)
            if tk_sach and tk_sach in toan_van:
                trung.append(tk)
                if tk_sach in trich_yeu:
                    trung_trong_trich_yeu = True

        # Từ khóa nằm ngay trong trích yếu thì một cái là đủ: trích yếu là
        # chỗ văn bản nói thẳng nó về việc gì, không phải nhắc thoáng qua.
        du_manh = len(trung) >= nguong or (trung_trong_trich_yeu and trung)
        if not du_manh:
            return None

        thieu = [
            muc
            for muc in lv.get("can_cu_thuong_dung", [])
            if not self._da_vien_dan(muc)
        ]
        if not thieu:
            return None
        return _LinhVucKhop(lv["ma"], lv["ten"], trung, thieu)

    def _doc_trich_yeu(self) -> str:
        for chi_so, nd in sorted(self.thanh_phan.items()):
            if nd.ma_thanh_phan == TRICH_YEU:
                return self.tai_lieu.cac_doan[chi_so].van_ban
        return ""

    def _da_vien_dan(self, muc: dict) -> bool:
        """Văn bản này đã có mặt trong phần căn cứ chưa."""
        so = muc.get("so_ky_hieu")
        if so and chuan_hoa_so_ky_hieu(so) in self._khoa_da_vien_dan:
            return True
        return any(
            _khong_dau_thuong(tk) in self._can_cu_khong_dau
            for tk in muc.get("tu_khoa_nhan_dien", [])
            if tk
        )

    def _bao_goi_y(self, khop: _LinhVucKhop, muc: dict) -> None:
        ten_goi = muc.get("ten_goi", "văn bản gốc của lĩnh vực")
        so = muc.get("so_ky_hieu")
        nhac_den = f"{ten_goi} (số {so})" if so else ten_goi
        vai_tro = muc.get("vai_tro", "")

        self._them(
            ma="D.goi_y_can_cu_linh_vuc",
            muc_do=MucDo.NHAC_NHO,
            tieu_de=f"Cân nhắc bổ sung căn cứ về {khop.ten.lower()}",
            mo_ta=(
                f"Văn bản có nhắc tới {khop.ten.lower()} "
                f"({', '.join(khop.tu_khoa_trung[:3])}), nhưng phần căn cứ "
                f"chưa thấy {nhac_den}"
                + (f" — {vai_tro}." if vai_tro else ".")
                + " Đây là gợi ý nghiệp vụ, không phải quy định: nếu văn bản "
                "chỉ nhắc tới lĩnh vực này mà không quyết định gì thuộc lĩnh "
                "vực đó thì không cần bổ sung."
            ),
            goi_y=(
                f"Nếu văn bản thực sự giải quyết việc thuộc {khop.ten.lower()}, "
                f"bổ sung dòng căn cứ dẫn {ten_goi} và đặt đúng thứ tự thứ bậc."
            ),
            can_cu_quy_dinh=(
                "Bảng căn cứ theo lĩnh vực của đơn vị — dữ liệu nghiệp vụ, "
                "văn thư của phường CHƯA xác nhận"
            ),
            vi_tri=ViTri(
                chi_so_doan=self.chi_so_neo,
                trich_doan=_cat_ngan(self.cac_dong_can_cu[-1][1]),
                ten_thanh_phan="Căn cứ pháp lý",
            ),
            gia_tri_yeu_cau=nhac_den,
            # Luôn cần người xác nhận: máy đoán lĩnh vực bằng từ khóa, mà từ
            # khóa thì không nói lên được văn bản đang quyết định chuyện gì.
            can_nguoi_xac_nhan=True,
        )


def kiem_tra_can_cu_thieu(
    tai_lieu: TaiLieu,
    thanh_phan: dict[int, ThanhPhanNhanDien],
    bang: dict,
) -> list[Loi]:
    """Điểm vào của Nhóm D."""
    return KiemTraCanCuThieu(tai_lieu, thanh_phan, bang).chay()
