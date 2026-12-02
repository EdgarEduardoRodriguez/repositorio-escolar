FROM node:24-alpine AS frontend
WORKDIR /frontend
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.js styles.css auth.css paleta.css repositorio-escolar-hero-bob.png ./
COPY src ./src
RUN npm run build

FROM python:3.12-slim
ARG APP_COMMIT=local
ENV APP_COMMIT=$APP_COMMIT
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py repository.py rds_runtime.py ./
COPY --from=frontend /frontend/dist ./dist
EXPOSE 8080
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "app:app"]
