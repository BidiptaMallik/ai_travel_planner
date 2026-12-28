FROM python:3.13-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements-prod.txt && python docker/links.py && useradd -m app && chown -R app /app
USER app
ENV APP_ENV=prod
EXPOSE 8000
CMD ["uvicorn", "prod.api:app", "--host", "0.0.0.0", "--port", "8000"]
