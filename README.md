# Conecta BR

Sua conversa. Sua privacidade. Suas regras.

Aplicação web em desenvolvimento para assinantes com chat Matrix cifrado, grupos privados, anexos cifrados e cobrança Pix. A [matriz de requisitos](REQUIREMENTS_MATRIX.md) identifica as lacunas da finalização comercial. Os [resultados de testes](TEST_REPORT.md) descrevem o ambiente verificado.

## Iniciar localmente

Clone a branch de integração durante a revisão do [PR #1](https://github.com/anonimatoo/CONECTA-BR/pull/1).

```powershell
git clone --branch integracao-conecta-br https://github.com/anonimatoo/CONECTA-BR.git
```

Requisitos. Python 3.12, Docker e Compose v2. No Windows 11, Docker Desktop com WSL 2 e Python. Use o nome de projeto Compose já utilizado caso esteja atualizando uma instância existente.

```sh
python3 scripts/setup.py && docker compose up --wait -d database && docker compose build app && docker compose run --no-deps --rm app python migrate_db.py && docker compose up --no-build -d
```

Abra **http://localhost:3000**. A verificação HTTP está em **http://localhost:3000/api/health**. A PWA depende de navegador compatível e origem local ou HTTPS. O Postgres e o Synapse permanecem na rede interna do Compose.

Em Windows 11, execute no PowerShell **`./scripts/install-windows.ps1`**. Os demais comandos são **`./scripts/start-windows.ps1`**, **`./scripts/stop-windows.ps1`**, **`./scripts/diagnose-windows.ps1`** e **`./scripts/update-windows.ps1 -DiretorioDeBackup C:/backups/conecta-antes`**.

### Build em duas etapas

A imagem tem um estágio Node para compilar a interface e um estágio Python que leva somente dependências de produção, código e artefatos estáticos. Em ambiente com armazenamento Docker limitado, compile o frontend no host e selecione o estágio pré-compilado.

```sh
npm --prefix frontend ci && npm --prefix frontend run build && docker compose build --build-arg WEB_STAGE=prebuilt app && docker compose up --no-build -d
```

Se a rede exigir uma CA confiável, passe-a como segredo do BuildKit. Exemplo para a pasta e o projeto Compose com o nome `conecta-br`.

```sh
docker build --build-arg WEB_STAGE=prebuilt --secret id=build_ca,src=/caminho/ca.pem -t conecta-br-app . && docker compose up --no-build -d
```

### Migrações

Em instalações existentes, faça backup primeiro e inicie o PostgreSQL. Execute `docker compose run --no-deps --rm app python migrate_db.py` com a imagem atualizada. A revisão `0001` cria o esquema inicial em banco vazio. Em banco legado, o utilitário verifica a equivalência do esquema antes de marcar a revisão. Confira com `docker compose run --no-deps --rm app alembic check`.

### Proprietário, logo e Stripe

1. Abra o endereço local, crie uma conta e escaneie o QR Code com o Google Authenticator ou outro app TOTP. Confirme o código de seis dígitos.
2. Execute `docker compose exec app python manage_owner.py seu_usuario`. O comando precisa de acesso operacional ao Docker e requer conta com TOTP confirmado.
3. Entre em **Administração → Stripe Pix**. Siga [STRIPE_SETUP.md](STRIPE_SETUP.md) para a configuração e validação.
4. Importe o logotipo oficial com `python scripts/logotipo.py /caminho/para/logo.png` após instalar Pillow. O original fica em `assets/`. O script gera WebP, ICO, PNG de 192 e 512 px e a variante maskable. Recompile para publicar a arte. A versão atual usa a identidade provisória enquanto o arquivo oficial está indisponível.

### Backup e execução remota

- Backup Windows. Execute `./scripts/backup.ps1 -Destino C:/backups/conecta-01` durante janela de manutenção. Guarde `.env` e `infra/local/` separadamente em armazenamento protegido.
- Restauração Windows. Execute `./scripts/restore.ps1 -Origem C:/backups/conecta-01 -Projeto conecta-restore-01`. O script restaura em volumes de um projeto novo e não inicia o app. Confira segredos e validação antes de usar.
- Compose com TLS. Configure DNS, `APP_ORIGIN=https://SEU_DOMINIO` e `CONECTA_DOMAIN`. Execute `docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d`. Esta é uma configuração de infraestrutura a ser validada no seu domínio. Consulte [SECURITY_REPORT.md](SECURITY_REPORT.md) antes de uma implantação.
- Atualização. Faça backup, valide a versão e execute `docker compose up --build -d`. A PWA oferece ativação do novo service worker quando disponível. A verificação criptográfica de distribuições e o rollback automatizado seguem pendentes.

### Testes

```sh
cd backend && python -m pip install -r requirements-dev.txt && python -m pytest -q
```

```sh
cd frontend && npm ci && npm run build
```

Para executar o E2E use uma instância descartável, Playwright e Chromium. Execute `CONECTA_E2E_DATABASE=descartavel CONECTA_E2E_EXTENDED=1 node scripts/e2e.cjs`. O script prepara assinaturas diretamente no banco de teste e exercita navegador e Matrix reais. `CONECTA_E2E_ORIGIN`, `PLAYWRIGHT_MODULE` e `CONECTA_CHROMIUM` aceitam origem e caminhos alternativos. Use `CONECTA_E2E_DATABASE_NAME` se a aplicação de teste apontar para um banco PostgreSQL dedicado. A opção `CONECTA_E2E_OWNER=1` também exercita o proprietário e requer uma base descartável sem proprietário definido.

- [Arquitetura](ARCHITECTURE.md)
- [Progresso](PROGRESS.md)
- [Histórico de alterações](CHANGELOG.md)
- [Licenças de terceiros](THIRD_PARTY_LICENSES.md)
