FROM python:3.11-slim

WORKDIR /app

# 시스템 의존성 설치
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Python 의존성 복사 및 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 애플리케이션 코드 복사
COPY . .

# 환경 변수 설정 (필요시 덮어쓸 수 있음)
ENV PYTHONUNBUFFERED=1
ENV DEBUG=false
ENV LOG_LEVEL=INFO

# 진입점 설정
ENTRYPOINT ["python", "app.py"]



