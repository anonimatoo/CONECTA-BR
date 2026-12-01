"""Gera segredos locais sem modificar uma configuração já criada."""
from argparse import ArgumentParser
from base64 import urlsafe_b64encode
from pathlib import Path
from secrets import token_bytes, token_hex
import os
import re

parser = ArgumentParser()
parser.add_argument("--matrix-name", default="conecta.local")
parser.add_argument("--port", type=int, default=3000)
parser.add_argument("--origin")
options = parser.parse_args()
origin = options.origin or f"http://localhost:{options.port}"
if not re.fullmatch(r"[a-zA-Z0-9.-]+", options.matrix_name):
    parser.error("Nome do servidor Matrix inválido.")
if not re.fullmatch(r"https?://[a-zA-Z0-9.-]+(?::[0-9]+)?", origin):
    parser.error("Informe a URL HTTP ou HTTPS sem barra final.")
if not 1024 <= options.port <= 65535:
    parser.error("Informe uma porta entre 1024 e 65535.")

root = Path(__file__).resolve().parent.parent
env_file = root / ".env"
infra = root / "infra" / "local"
config = infra / "homeserver.yaml"
if env_file.exists() or config.exists():
    raise SystemExit("Já existe configuração local. Preserve as chaves e edite os arquivos existentes.")

matrix_secret = token_hex(32)
encryption_key = urlsafe_b64encode(token_bytes(32)).decode()
infra.mkdir(mode=0o700, parents=True, exist_ok=True)
env_file.touch(mode=0o600, exist_ok=False)
env_file.write_text(f"""APP_ORIGIN={origin}
APP_PORT={options.port}
APP_ENCRYPTION_KEY={encryption_key}
POSTGRES_PASSWORD={token_hex(32)}
MATRIX_SERVER_NAME={options.matrix_name}
SYNAPSE_UID={getattr(os, "getuid", lambda: 991)()}
SYNAPSE_GID={getattr(os, "getgid", lambda: 991)()}
MATRIX_REGISTRATION_SECRET={matrix_secret}
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
""", encoding="utf-8")
config.touch(mode=0o600, exist_ok=False)
config.write_text(f"""server_name: "{options.matrix_name}"
pid_file: /data/homeserver.pid
public_baseurl: "{origin}/"
listeners:
  - port: 8008
    bind_addresses: ["0.0.0.0"]
    tls: false
    type: http
    resources:
      - names: [client]
registration_shared_secret: "{matrix_secret}"
macaroon_secret_key: "{token_hex(32)}"
form_secret: "{token_hex(32)}"
enable_registration: false
enable_metrics: false
report_stats: false
allow_public_rooms_without_auth: false
allow_public_rooms_over_federation: false
federation_domain_whitelist: []
enable_media_repo: false
url_preview_enabled: false
serve_server_wellknown: false
suppress_key_server_warning: true
trusted_key_servers: []
signing_key_path: /data/homeserver.signing.key
database:
  name: sqlite3
  args:
    database: /data/homeserver.db
""", encoding="utf-8")
print("Configuração local criada. Execute docker compose up --build -d")
