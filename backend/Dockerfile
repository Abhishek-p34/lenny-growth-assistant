FROM python:3.12-slim
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY frontend/ /srv/frontend/
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0"]
