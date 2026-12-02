FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md requirements-tested.txt ./
COPY src/ src/
RUN pip install --no-cache-dir -c requirements-tested.txt . && useradd --create-home mentoros
USER mentoros
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)"
CMD ["uvicorn", "mentoros_ai.main:app", "--host", "0.0.0.0", "--port", "8000"]
