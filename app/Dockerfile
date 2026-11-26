# Drop My Info · web (UI + REST API + 처리 워커). AI는 호스트의 AI 브리지가 맡는다(05 §3).
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY dmi ./dmi
COPY web ./web
ENV DMI_DATA=/data DMI_HOST=0.0.0.0 DMI_PORT=8780 PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8780
CMD ["python", "-m", "dmi.main"]
