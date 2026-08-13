// Cấu trúc dữ liệu trả về từ máy chủ — khớp với backend/app/models.py

export type MucDo = "nghiêm trọng" | "cần sửa" | "nhắc nhở";

export interface ViTri {
  chi_so_doan: number | null;
  trich_doan: string | null;
  ten_thanh_phan: string | null;
}

export interface Loi {
  ma: string;
  nhom: string;
  muc_do: MucDo;
  tieu_de: string;
  mo_ta: string;
  goi_y: string | null;
  can_cu_quy_dinh: string;
  vi_tri: ViTri;
  gia_tri_hien_tai: string | null;
  gia_tri_yeu_cau: string | null;
  can_nguoi_xac_nhan: boolean;
  tu_sua_duoc: boolean;
}

export interface ThongTinVanBan {
  ten_file: string;
  dinh_dang: string;
  so_doan: number;
  so_tu: number;
  loai_van_ban: string | null;
  so_ky_hieu: string | null;
  co_quan_ban_hanh: string | null;
  trich_yeu: string | null;
  ngay_ban_hanh: string | null;
  kho_giay: string | null;
  da_qua_chuyen_doi: boolean;
  so_thay_doi_chua_chap_nhan: number;
}

export interface ThongKe {
  tong_so_loi: number;
  nghiem_trong: number;
  can_sua: number;
  nhac_nho: number;
  theo_nhom: Record<string, number>;
}

/** Một đoạn của văn bản, dùng để dựng lại trên màn hình */
export interface DoanHienThi {
  chi_so: number;
  van_ban: string;
  la_dong_trong: boolean;
  ma_thanh_phan: string | null;
  ten_thanh_phan: string | null;
  do_tin_cay: number;
  can_le: string | null;
  in_dam: boolean;
  in_nghieng: boolean;
  co_chu_pt: number | null;
  phong: string | null;
  trong_bang: boolean;
  so_loi: number;
}

export type TrangThaiSoSanh =
  | "khớp"
  | "thiếu"
  | "không được có"
  | "sai thứ tự"
  | "không bắt buộc";

export interface DongSoSanh {
  ma_thanh_phan: string;
  ten_thanh_phan: string;
  trang_thai: TrangThaiSoSanh;
  ben_toi: string[];
  cac_chi_so_doan: number[];
  ben_mau: string | null;
  bat_buoc: boolean;
  ghi_chu: string | null;
  khac_biet: string[];
}

export interface KetQuaSoSanh {
  ma_mau: string;
  ten_mau: string;
  mo_ta: string | null;
  tu_dong_nhan_dien: boolean;
  can_cu_quy_dinh: string;
  cac_dong: DongSoSanh[];
  so_thanh_phan_khop: number;
  so_thanh_phan_thieu: number;
  so_thanh_phan_sai_cho: number;
}

export interface MauVanBanTomTat {
  ma: string;
  ten: string;
  mo_ta: string | null;
}

export interface BaoCao {
  thanh_cong: boolean;
  thong_bao_loi: string | null;
  van_ban: ThongTinVanBan;
  cac_loi: Loi[];
  thong_ke: ThongKe;
  cac_kiem_tra_da_chay: string[];
  cac_kiem_tra_chua_chay: string[];
  so_loi_tu_sua_duoc: number;
  so_loi_phai_sua_tay: number;
  ma_phien: string | null;
  noi_dung_van_ban: DoanHienThi[];
  so_sanh_mau: KetQuaSoSanh | null;
}

/** Tóm tắt việc đã sửa, máy chủ gửi kèm trong tiêu đề X-Tom-Tat-Sua */
export interface TomTatSua {
  so_thay_doi: number;
  da_sua: string[];
  phai_sua_tay: string[];
}

/** Chuyển mức độ tiếng Việt có dấu thành tên lớp CSS */
export function lopMucDo(mucDo: MucDo): string {
  switch (mucDo) {
    case "nghiêm trọng":
      return "nghiem-trong";
    case "cần sửa":
      return "can-sua";
    default:
      return "nhac-nho";
  }
}

/** Trạng thái đối chiếu -> tên lớp CSS (tiếng Việt có dấu không dùng làm lớp được) */
export function lopTrangThai(tt: TrangThaiSoSanh): string {
  switch (tt) {
    case "khớp":
      return "khop";
    case "thiếu":
      return "thieu";
    case "không được có":
      return "khong-duoc-co";
    case "sai thứ tự":
      return "sai-thu-tu";
    default:
      return "tuy-chon";
  }
}
