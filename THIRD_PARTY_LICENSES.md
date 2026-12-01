# Licenças de terceiros

| Componente | Licença |
|---|---|
| React, React DOM, Vite e Vite Plugin PWA | MIT |
| TypeScript, Matrix JS SDK e Matrix Encrypt Attachment | Apache-2.0 |
| Matrix Rust SDK e Rust Crypto WASM | Apache-2.0 |
| Lucide React | ISC |
| FastAPI, Uvicorn, SQLAlchemy, Stripe Python e PyOTP | MIT ou BSD-3-Clause conforme o pacote (Uvicorn usa BSD-3-Clause) |
| Alembic | MIT |
| HTTPX | BSD-3-Clause |
| cryptography | Apache-2.0 ou BSD-3-Clause |
| Psycopg 3 | LGPL-3.0 |
| argon2-cffi | MIT |
| qrcode | BSD-3-Clause |
| PostgreSQL | PostgreSQL License |
| Synapse | AGPL-3.0 |
| Caddy | Apache-2.0 |

A versão instalada de cada dependência npm consta em `frontend/package-lock.json`. Os pacotes Python diretos constam em `backend/requirements.txt`. Dependências transitivas conservam os próprios avisos de licença. O uso do SDK Stripe não altera os termos do serviço Stripe.
