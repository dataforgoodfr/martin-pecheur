FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/

# Un utilisateur sans droits, désigné par son numéro : le cluster vérifie
# qu'un pod ne tourne pas en root (runAsNonRoot dans deploy/).
USER 10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
