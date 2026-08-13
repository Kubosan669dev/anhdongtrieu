/** @type {import('next').NextConfig} */
const nextConfig = {
  // Chạy trong mạng nội bộ, không dùng dịch vụ tối ưu ảnh bên ngoài
  images: { unoptimized: true },
};

export default nextConfig;
