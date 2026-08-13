FROM node:22-slim

# Tắt gửi dữ liệu đo đạc ngay từ lúc dựng ảnh, không chỉ lúc chạy
ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /srv

COPY package.json package-lock.json* ./
RUN npm install

COPY . .

EXPOSE 3000

CMD ["npm", "run", "dev"]
