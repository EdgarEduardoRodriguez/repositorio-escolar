import os
import re
from decimal import Decimal
from pathlib import Path

import boto3
from boto3.dynamodb.conditions import Key
from flask import Flask, jsonify, request, send_from_directory
from repository import configure_repository
from rds_runtime import configure_rds


APP_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = APP_DIR / "dist"
TABLE_NAME = os.environ.get("TABLE_NAME")
AWS_REGION = os.environ.get("AWS_REGION")
COURSE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
FRONTEND_ROUTES = {"index.html", "login", "login.html", "registro", "registro.html", "mis-archivos"}
PUBLIC_ASSET_EXTENSIONS = {".png", ".jpg", ".jpeg", ".svg", ".webp", ".ico", ".css", ".js", ".woff", ".woff2"}

app = Flask(__name__, static_folder=None)
configure_repository(app)
configure_rds(app)


def json_value(value):
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    raise TypeError(f"Tipo no serializable: {type(value).__name__}")


@app.get("/")
def home():
    return frontend_page()


def frontend_page(status=200):
    if not (FRONTEND_DIR / "index.html").is_file():
        return jsonify(error="Falta compilar React. Ejecuta npm ci y npm run build, o usa npm run dev para desarrollar."), 503
    response = send_from_directory(FRONTEND_DIR, "index.html")
    response.status_code = status
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health():
    return jsonify(status="ok", proyecto="Repositorio Escolar"), 200


@app.get("/release.json")
def release():
    response = jsonify(commit=os.environ.get("APP_COMMIT", "local"))
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/documentos")
def documents():
    course = request.args.get("curso", "AWS-101").strip().upper()
    if not COURSE_PATTERN.fullmatch(course):
        return jsonify(error="El parámetro curso no es válido."), 400
    if not TABLE_NAME or not AWS_REGION:
        return jsonify(error="Falta configurar la tabla o la región del repositorio."), 503

    try:
        table = boto3.resource("dynamodb", region_name=AWS_REGION).Table(TABLE_NAME)
        result = table.query(
            KeyConditionExpression=Key("pk").eq(f"CURSO#{course}"),
            ProjectionExpression="pk, sk, documento_id, titulo, autor, estado, #url",
            ExpressionAttributeNames={"#url": "url"},
        )
    except Exception:
        app.logger.exception("No fue posible consultar DynamoDB")
        return jsonify(error="El repositorio no está disponible temporalmente."), 503

    return app.response_class(
        response=app.json.dumps(
            {
                "proyecto": "Repositorio Escolar",
                "consulta": course,
                "cantidad": result.get("Count", 0),
                "documentos": result.get("Items", []),
                "soloLectura": True,
            },
            default=json_value,
        ),
        status=200,
        mimetype="application/json",
    )


@app.get("/<path:filename>")
def static_files(filename):
    if filename in FRONTEND_ROUTES:
        return frontend_page()
    target = (FRONTEND_DIR / filename).resolve()
    assets_dir = (FRONTEND_DIR / "assets").resolve()
    public_asset = (
        target.is_relative_to(assets_dir)
        and target.suffix.lower() in PUBLIC_ASSET_EXTENSIONS
    )
    if public_asset and target.is_relative_to(FRONTEND_DIR.resolve()) and target.is_file():
        return send_from_directory(FRONTEND_DIR, filename)
    if filename.startswith(("api/", "assets/")):
        return jsonify(error="Recurso no encontrado."), 404
    return frontend_page(404)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "8080")))

