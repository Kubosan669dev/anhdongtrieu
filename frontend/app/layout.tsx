import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Trợ lý kiểm tra văn bản — Phường Đông Triều",
  description:
    "Kiểm tra thể thức văn bản hành chính theo Nghị định 30/2020/NĐ-CP, " +
    "cấu trúc số ký hiệu và trật tự căn cứ pháp lý.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
