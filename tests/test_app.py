import unittest
import io
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
from unittest.mock import MagicMock, patch

import app as backend


class AppTests(unittest.TestCase):
    def setUp(self):
        self.client = backend.app.test_client()

    def test_public_pages(self):
        for path in ("/", "/index.html", "/login", "/login.html", "/registro", "/registro.html", "/mis-archivos"):
            with self.subTest(path=path):
                with self.client.get(path) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(b'id="root"', response.data)

    def test_compiled_assets(self):
        assets = list((backend.FRONTEND_DIR / "assets").iterdir())
        self.assertTrue(any(asset.suffix == ".js" for asset in assets))
        self.assertTrue(any(asset.suffix == ".png" for asset in assets))
        for asset in assets:
            with self.client.get(f"/assets/{asset.name}") as response:
                self.assertEqual(response.status_code, 200)

    def test_unknown_route_renders_react_404(self):
        with self.client.get("/ruta/desconocida") as response:
            self.assertEqual(response.status_code, 404)
            self.assertIn(b'id="root"', response.data)

    def test_missing_resource_is_not_html(self):
        for path in ("/assets/missing.js", "/api/missing"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
                self.assertIsNotNone(self.client.get(path).json)

    def test_missing_frontend_build(self):
        with TemporaryDirectory() as directory, patch.object(backend, "FRONTEND_DIR", Path(directory)):
            self.assertEqual(self.client.get("/").status_code, 503)

    def test_health(self):
        # P16: fallo intencional para demostrar que se bloquea el despliegue.
        self.assertEqual(self.client.get("/health").json["status"], "FALLO_INTENCIONAL_P16")

    def test_private_files_are_not_served(self):
        for path in ("/app.py", "/requirements.txt", "/Dockerfile", "/.git/config", "/.env", "/Paleta_Colores_Repositorio_Escolar.md", "/assets/../app.py", "/../app.py", "/tests/test_app.py", "/src/main.jsx", "/package.json", "/package-lock.json", "/node_modules/react/index.js", "/dist/index.html"):
            with self.subTest(path=path):
                with self.client.get(path) as response:
                    self.assertEqual(response.status_code, 404)

    def test_invalid_course(self):
        self.assertEqual(self.client.get("/api/documentos?curso=invalid!").status_code, 400)

    def test_missing_configuration(self):
        with patch.object(backend, "TABLE_NAME", None):
            self.assertEqual(self.client.get("/api/documentos").status_code, 503)

    def test_documents_without_aws_calls(self):
        table = MagicMock()
        table.query.return_value = {"Count": 1, "Items": [{"titulo": "Prueba", "version": Decimal("1")}]}
        with patch.object(backend, "TABLE_NAME", "tabla-prueba"), patch.object(backend, "AWS_REGION", "us-east-1"), patch.object(backend.boto3, "resource") as resource:
            resource.return_value.Table.return_value = table
            response = self.client.get("/api/documentos?curso=aws-101")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["consulta"], "AWS-101")
            self.assertEqual(response.json["documentos"][0]["version"], 1)
            table.query.assert_called_once()


class PrivateRepositoryTests(unittest.TestCase):
    headers = {"X-Repository-Request": "1"}
    password = "prueba-503-segura"

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.data = Path(directory)
        self.enterContext(patch.dict(backend.app.config, REPOSITORY_DATA=self.data, REPOSITORY_BUCKET=""))
        self.client = backend.app.test_client()

    def register(self, client, email):
        return client.post("/api/auth/register", headers=self.headers, json={
            "given_name": "Alumno", "family_name": "Demo", "email": email, "password": self.password,
        })

    def test_upload_move_relogin_and_isolation(self):
        self.assertEqual(self.client.get("/api/repository").status_code, 401)
        self.assertEqual(self.register(self.client, "uno@example.test").status_code, 201)
        folder = self.client.post("/api/repository/folders", headers=self.headers, json={"name": "AWS"}).json["id"]
        nested = self.client.post("/api/repository/folders", headers=self.headers,
                                  json={"name": "Entregas", "parent": folder}).json["id"]
        response = self.client.post("/api/repository/files", headers=self.headers, data={
            "folder": folder, "file": (io.BytesIO(b"entrega escolar"), "tarea.txt"),
        })
        self.assertEqual(response.status_code, 201)
        identifier = response.json["id"]
        item = f"/api/repository/files/{identifier}"
        self.assertEqual(self.client.patch(item, headers=self.headers, json={"folder": nested}).status_code, 200)
        self.assertEqual(self.client.get(f"/api/repository?folder={folder}").json["files"], [])
        self.assertEqual(self.client.post("/api/auth/logout", headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get(f"{item}/download").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", headers=self.headers, json={
            "email": "uno@example.test", "password": self.password,
        }).status_code, 200)
        listing = self.client.get(f"/api/repository?folder={nested}")
        self.assertEqual(listing.json["files"][0]["name"], "tarea.txt")
        with self.client.get(f"{item}/download") as download:
            self.assertEqual(download.data, b"entrega escolar")
            self.assertIn("attachment", download.headers["Content-Disposition"])
        with self.client.get(f"/.repository-data/files/{identifier}") as response:
            self.assertEqual(response.status_code, 404)
        other = backend.app.test_client()
        self.assertEqual(self.register(other, "dos@example.test").status_code, 201)
        self.assertEqual(other.get("/api/repository").json["folders"], [])
        self.assertEqual(other.get(f"/api/repository?folder={nested}").status_code, 404)
        self.assertEqual(other.get(f"{item}/download").status_code, 404)
        self.assertEqual(other.patch(item, headers=self.headers, json={"folder": ""}).status_code, 404)
        self.assertEqual(other.post("/api/repository/files", headers=self.headers, data={
            "folder": nested, "file": (io.BytesIO(b"x"), "ajeno.txt"),
        }).status_code, 404)
        with closing(sqlite3.connect(self.data / "repository.sqlite3")) as db:
            self.assertNotIn(self.password, db.execute("SELECT password_hash FROM accounts").fetchone()[0])

    def test_upload_validation_and_duplicate_preserves_original(self):
        self.register(self.client, "demo@example.test")
        url = "/api/repository/files"
        self.assertEqual(self.client.post(url).status_code, 403)
        for filename, contents, expected in (
            ("../escape.txt", b"x", 400), ("programa.exe", b"x", 415),
            ("vacio.txt", b"", 400), ("grande.txt", b"x" * (25 * 1024 * 1024 + 1), 413),
            ("tarea.txt", b"original", 201), ("TAREA.txt", b"reemplazo", 409),
        ):
            with self.subTest(filename=filename):
                self.assertEqual(self.client.post(url, headers=self.headers, data={
                    "file": (io.BytesIO(contents), filename),
                }).status_code, expected)
        self.assertEqual([file.read_bytes() for file in (self.data / "files").iterdir()], [b"original"])

    def test_s3_failure_keeps_catalog_consistent(self):
        from botocore.exceptions import ClientError
        self.register(self.client, "nube@example.test")
        with patch.dict(backend.app.config, REPOSITORY_BUCKET="bucket-prueba"), patch("repository.s3_client") as client:
            s3 = client.return_value
            s3.put_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "PutObject")
            response = self.client.post("/api/repository/files", headers=self.headers,
                                        data={"file": (io.BytesIO(b"x"), "archivo.txt")})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(self.client.get("/api/repository").json["files"], [])
            s3.put_object.side_effect = None
            s3.put_object.return_value = {"VersionId": "version-prueba"}
            response = self.client.post("/api/repository/files", headers=self.headers,
                                        data={"file": (io.BytesIO(b"x"), "文档.txt")})
            self.assertEqual(response.status_code, 201)
            upload = s3.put_object.call_args.kwargs
            self.assertEqual(upload["Bucket"], "bucket-prueba")
            self.assertTrue(upload["Key"].startswith("repositorio-escolar/usuarios/"))
            self.assertFalse((self.data / "files").exists())
            body = MagicMock()
            body.iter_chunks.return_value = iter([b"x"])
            s3.get_object.return_value = {"Body": body, "ContentLength": 1}
            with self.client.get(f"/api/repository/files/{response.json['id']}/download") as download:
                self.assertEqual(download.data, b"x")
                self.assertIn("filename*=UTF-8''", download.headers["Content-Disposition"])
            s3.get_object.assert_called_once_with(Bucket="bucket-prueba", Key=upload["Key"], VersionId="version-prueba")


if __name__ == "__main__":
    unittest.main()
