# Python 3.12 chứ không phải 3.14 của máy: nhiều thư viện xử lý tài liệu
# và xử lý ngôn ngữ tiếng Việt chưa hỗ trợ 3.14.
FROM python:3.12-slim

# LibreOffice để chuyển .doc (Word 97-2003) sang .docx trước khi đọc.
# Cài bản không giao diện cho nhẹ.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libreoffice-writer-nogui \
        fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY tests ./tests

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
