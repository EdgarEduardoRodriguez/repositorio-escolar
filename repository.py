"""Private folders, account sessions and document storage for the prototype."""

import hashlib
import os
import re
import secrets
import shutil
import sqlite3
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from flask import Blueprint, Response, current_app, jsonify, request, send_file
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename


repository = Blueprint("repository", __name__, url_prefix="/api")
FILE_LIMIT = 25 * 1024 * 1024
SESSION_TTL = 8 * 60 * 60
COOKIE = "repositorio_session"
EXTENSIONS = set(".pdf .doc .docx .xls .xlsx .ppt .pptx .txt .csv .odt .ods .odp .png .jpg .jpeg .webp .zip".split())
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL, password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id),
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS folders (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id),
    parent TEXT NOT NULL, name TEXT NOT NULL,
    UNIQUE(owner, parent, name COLLATE NOCASE)
);
CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id),
    folder TEXT NOT NULL, name TEXT NOT NULL, size INTEGER NOT NULL,
    uploaded_at INTEGER NOT NULL, bucket TEXT, version TEXT,
    UNIQUE(owner, folder, name COLLATE NOCASE)
);
"""


class RepositoryError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def configure_repository(app):
    app.config.update(
        REPOSITORY_DATA=Path(os.getenv("REPOSITORY_DATA_DIR", Path(app.root_path) / ".repository-data")).resolve(),
        REPOSITORY_BUCKET=os.getenv("REPOSITORY_S3_BUCKET", "").strip(),
        REPOSITORY_SECURE_COOKIE=os.getenv("REPOSITORY_SECURE_COOKIE") == "1",
        MAX_CONTENT_LENGTH=FILE_LIMIT + 1024 * 1024,
        MAX_FORM_PARTS=12,
    )
    app.register_blueprint(repository)

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(error="El archivo supera el límite de 25 MB."), 413


@contextmanager
def database():
    directory = current_app.config["REPOSITORY_DATA"]
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    connection = sqlite3.connect(directory / "repository.sqlite3", timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        with connection:
            yield connection
    finally:
        connection.close()


@repository.errorhandler(RepositoryError)
def repository_error(error):
    return jsonify(error=str(error)), error.status


@repository.errorhandler(sqlite3.Error)
@repository.errorhandler(OSError)
@repository.errorhandler(BotoCoreError)
@repository.errorhandler(ClientError)
def storage_error(error):
    current_app.logger.error("Error del repositorio: %s", type(error).__name__)
    return jsonify(error="El almacenamiento no está disponible. Intenta de nuevo."), 503


@repository.before_request
def require_app_request():
    # A cross-origin form cannot send this header. The API has no CORS allowance.
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get("X-Repository-Request") != "1":
        raise RepositoryError("Solicitud no autorizada.", 403)


@repository.after_request
def private_response(response):
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise RepositoryError("Envía los datos del formulario.")
    return data


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def account(db):
    token = request.cookies.get(COOKIE)
    if token:
        result = db.execute(
            """SELECT accounts.id, accounts.name, accounts.email
               FROM sessions JOIN accounts ON accounts.id = sessions.owner
               WHERE token_hash = ? AND expires > ?""",
            (token_hash(token), int(time.time())),
        ).fetchone()
        if result:
            return result
    raise RepositoryError("Inicia sesión para acceder a tus archivos.", 401)


def login_response(db, user, status=200):
    previous = request.cookies.get(COOKIE)
    if previous:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(previous),))
    now = int(time.time())
    db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token_hash(token), user["id"], now + SESSION_TTL))
    response = jsonify(user={"name": user["name"], "email": user["email"]})
    response.status_code = status
    response.set_cookie(COOKIE, token, max_age=SESSION_TTL, httponly=True, samesite="Lax",
                        secure=current_app.config["REPOSITORY_SECURE_COOKIE"])
    return response


def credentials(data):
    email = data.get("email")
    password = data.get("password")
    email = email.strip().casefold() if isinstance(email, str) else ""
    if len(email) > 254 or not EMAIL.fullmatch(email):
        raise RepositoryError("Escribe un correo electrónico válido.")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise RepositoryError("La contraseña debe tener de 8 a 128 caracteres.")
    return email, password


@repository.post("/auth/register")
def register():
    data = payload()
    email, password = credentials(data)
    names = [data.get(key) for key in ("given_name", "family_name")]
    if any(not isinstance(name, str) or not 1 <= len(name.strip()) <= 80 for name in names):
        raise RepositoryError("Escribe tu nombre y apellido.")
    user = {"id": uuid4().hex, "name": " ".join(name.strip() for name in names), "email": email}
    password_hash = generate_password_hash(password)
    with database() as db:
        try:
            db.execute("INSERT INTO accounts VALUES (?, ?, ?, ?)", (user["id"], email, user["name"], password_hash))
        except sqlite3.IntegrityError as error:
            raise RepositoryError("Ya existe una cuenta con este correo.", 409) from error
        return login_response(db, user, 201)


@repository.post("/auth/login")
def login():
    email, password = credentials(payload())
    with database() as db:
        user = db.execute("SELECT * FROM accounts WHERE email = ?", (email,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            raise RepositoryError("El correo o la contraseña son incorrectos.", 401)
        return login_response(db, user)


@repository.post("/auth/logout")
def logout():
    token = request.cookies.get(COOKIE)
    if token:
        with database() as db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
    response = jsonify(ok=True)
    response.delete_cookie(COOKIE, httponly=True, samesite="Lax",
                           secure=current_app.config["REPOSITORY_SECURE_COOKIE"])
    return response


def folder_id(db, owner, value):
    if value == "":
        return value
    if not isinstance(value, str) or not db.execute(
        "SELECT 1 FROM folders WHERE owner = ? AND id = ?", (owner, value)
    ).fetchone():
        raise RepositoryError("No se encontró la carpeta.", 404)
    return value


def item_name(value, limit):
    value = unicodedata.normalize("NFC", value.strip()) if isinstance(value, str) else ""
    if not 1 <= len(value) <= limit or value in {".", ".."} or any(
        ch in '/\\:*?"<>|' or unicodedata.category(ch).startswith("C") for ch in value
    ):
        raise RepositoryError(f"Usa un nombre válido de hasta {limit} caracteres, sin barras ni símbolos reservados.")
    return value


@repository.get("/repository")
def listing():
    with database() as db:
        user = account(db)
        owner = user["id"]
        folder = folder_id(db, owner, request.args.get("folder", ""))
        folders = db.execute("SELECT id, parent, name FROM folders WHERE owner = ? ORDER BY name COLLATE NOCASE", (owner,)).fetchall()
        files = db.execute(
            """SELECT id, folder, name, size, uploaded_at FROM files
               WHERE owner = ? AND folder = ? ORDER BY uploaded_at DESC, id""", (owner, folder),
        ).fetchall()
        return jsonify(user={"name": user["name"]}, folders=[dict(item) for item in folders],
                       files=[dict(item) for item in files],
                       storage="s3" if current_app.config["REPOSITORY_BUCKET"] else "local")


@repository.post("/repository/folders")
def create_folder():
    with database() as db:
        owner = account(db)["id"]
        data = payload()
        parent = folder_id(db, owner, data.get("parent", ""))
        name = item_name(data.get("name"), 80)
        identifier = uuid4().hex
        try:
            db.execute("INSERT INTO folders VALUES (?, ?, ?, ?)", (identifier, owner, parent, name))
        except sqlite3.IntegrityError as error:
            raise RepositoryError("Ya existe una carpeta con ese nombre aquí.", 409) from error
        return jsonify(id=identifier, parent=parent, name=name), 201


def s3_client():
    return boto3.client("s3", region_name=os.getenv("AWS_REGION") or None)


def object_key(owner, identifier):
    return f"repositorio-escolar/usuarios/{owner}/{identifier}"


def local_object(identifier):
    return current_app.config["REPOSITORY_DATA"] / "files" / identifier


@repository.post("/repository/files")
def upload():
    stored = False
    bucket = current_app.config["REPOSITORY_BUCKET"]
    identifier = uuid4().hex
    version = None
    try:
        with database() as db:
            owner = account(db)["id"]
            folder = folder_id(db, owner, request.form.get("folder", ""))
            document = request.files.get("file")
            if not document or not document.filename:
                raise RepositoryError("Selecciona un archivo.")
            name = item_name(document.filename, 180)
            if Path(name).suffix.lower() not in EXTENSIONS:
                raise RepositoryError("Este formato no está admitido.", 415)
            document.stream.seek(0, 2)
            size = document.stream.tell()
            document.stream.seek(0)
            if size == 0 or size > FILE_LIMIT:
                raise RepositoryError("Elige un archivo de 1 byte a 25 MB.", 413 if size else 400)
            uploaded_at = int(time.time())
            if db.execute(
                "SELECT 1 FROM files WHERE owner = ? AND folder = ? AND name = ? COLLATE NOCASE",
                (owner, folder, name),
            ).fetchone():
                raise RepositoryError("Ya existe un archivo con ese nombre en la carpeta.", 409)
            if bucket:
                result = s3_client().put_object(
                    Bucket=bucket, Key=object_key(owner, identifier), Body=document.stream,
                    ContentLength=size, ContentType="application/octet-stream",
                    ServerSideEncryption="AES256",
                )
                version = result.get("VersionId")
                stored = True
            else:
                target = local_object(identifier)
                target.parent.mkdir(mode=0o700, exist_ok=True)
                with target.open("xb") as destination:
                    stored = True
                    shutil.copyfileobj(document.stream, destination)
            try:
                db.execute("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                           (identifier, owner, folder, name, size, uploaded_at, bucket or None, version))
            except sqlite3.IntegrityError as error:
                raise RepositoryError("Ya existe un archivo con ese nombre en la carpeta.", 409) from error
    except Exception:
        if stored:
            try:
                if bucket:
                    options = {"VersionId": version} if version else {}
                    s3_client().delete_object(Bucket=bucket, Key=object_key(owner, identifier), **options)
                else:
                    local_object(identifier).unlink(missing_ok=True)
            except (OSError, BotoCoreError, ClientError):
                current_app.logger.warning("No se pudo retirar el objeto temporal %s", identifier)
        raise
    return jsonify(id=identifier, folder=folder, name=name, size=size, uploaded_at=uploaded_at), 201


def owned_file(db, owner, identifier):
    document = db.execute("SELECT * FROM files WHERE owner = ? AND id = ?", (owner, identifier)).fetchone()
    if document is None:
        raise RepositoryError("No se encontró el archivo.", 404)
    return document


@repository.patch("/repository/files/<identifier>")
def move_file(identifier):
    with database() as db:
        owner = account(db)["id"]
        owned_file(db, owner, identifier)
        folder = folder_id(db, owner, payload().get("folder"))
        try:
            db.execute("UPDATE files SET folder = ? WHERE owner = ? AND id = ?", (folder, owner, identifier))
        except sqlite3.IntegrityError as error:
            raise RepositoryError("La carpeta de destino ya tiene un archivo con ese nombre.", 409) from error
        return jsonify(id=identifier, folder=folder)


@repository.get("/repository/files/<identifier>/download")
def download(identifier):
    with database() as db:
        owner = account(db)["id"]
        document = owned_file(db, owner, identifier)
    if not document["bucket"]:
        return send_file(local_object(identifier), as_attachment=True, download_name=document["name"],
                         mimetype="application/octet-stream", conditional=False, etag=False)

    options = {"VersionId": document["version"]} if document["version"] else {}
    result = s3_client().get_object(Bucket=document["bucket"], Key=object_key(owner, identifier), **options)
    body = result["Body"]
    response = Response(body.iter_chunks(128 * 1024), mimetype="application/octet-stream")
    response.call_on_close(body.close)
    fallback = secure_filename(document["name"]) or "documento"
    encoded = quote(document["name"], safe="")
    response.headers["Content-Disposition"] = f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{encoded}"
    response.content_length = result["ContentLength"]
    return response
