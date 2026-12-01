# Conecta BR

Sua conversa. Sua privacidade. Suas regras.

Esta versão de desenvolvimento reúne a área do assinante, autenticação TOTP, conversas individuais no Matrix e integração com Pix avulso. Consulte [PROGRESS.md](PROGRESS.md) para acompanhar a implementação e a validação em relação ao escopo do produto.

## Instalação local

Pré-requisitos Linux/macOS. Python 3.12+, Docker e Compose v2. No Windows 11, use Python e Docker Desktop com WSL 2 e execute `./scripts/instalar-windows.ps1` no PowerShell. O script inicia os serviços usando as instalações existentes.

```sh
python3 scripts/setup.py
docker compose up --build -d
docker compose ps
curl http://localhost:3000/api/health
```

Abra **http://localhost:3000**. Use sempre a origem que consta em `APP_ORIGIN`. Para instalar a PWA em um navegador compatível, acesse pela origem local ou via HTTPS e use a opção de instalação do navegador.

A API inicializa o esquema da aplicação no PostgreSQL. O Synapse é privado na rede do Compose e usa SQLite neste perfil. Os volumes persistentes são `database` e `matrix`. O serviço web é a única porta publicada no Compose principal, em loopback. Não publique a porta do Synapse.

Em um ambiente com CA de rede corporativa, faça a build passando o certificado confiável como segredo do BuildKit. O certificado fica restrito ao passo de build.

```sh
docker build --secret id=build_ca,src=/caminho/para/ca.pem -t conecta-br-app .
docker compose up --no-build -d
```

O comando acima pressupõe que a pasta e o projeto Compose se chamem `conecta-br`.

## Logotipo oficial

A configuração inicial usa um ícone de escudo provisório. Para importar a imagem original do lobisomem, instale Pillow e execute:

```sh
python scripts/logotipo.py /caminho/para/logotipo.png
docker compose up --build -d app
```

O script guarda uma cópia original em `assets/` e gera WebP e ícones PNG em `frontend/public/`.

## Stripe Pix

1. Habilite Pix no painel Stripe da conta de teste elegível.
2. Registre `https://SEU-DOMINIO/api/stripe/webhook` com os quatro eventos `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `checkout.session.async_payment_failed` e `checkout.session.expired`. Para desenvolvimento local, encaminhe os eventos com o Stripe CLI.
3. Configure `STRIPE_SECRET_KEY` e `STRIPE_WEBHOOK_SECRET` no `.env`. Defina `APP_ORIGIN` com o endereço exato do frontend. Recrie o container da aplicação para aplicar as alterações.
4. Cadastre uma conta, configure o autenticador e inicie um Pix Basic em **Minha assinatura**. Complete o fluxo de teste na Stripe, verifique o evento entregue e atualize o status no Conecta BR.

O checkout usa preço em BRL, cobra por 30 dias e habilita acesso somente após um webhook assinado e conferido. Os preços oficiais de catálogo são R$ 29,90, R$ 59,90 e R$ 79,99. Esta versão inicia cobrança apenas para Basic, com os recursos disponíveis indicados na tela. O Pix Automático exige configuração própria de mandato e cobrança recorrente. As credenciais ficam em variáveis do servidor e o portal Stripe ainda está pendente.

Referências oficiais de implementação. [Stripe Pix](https://docs.stripe.com/payments/pix), [Checkout Sessions](https://docs.stripe.com/api/checkout/sessions/create), [Webhooks Stripe](https://docs.stripe.com/webhooks), [Synapse](https://element-hq.github.io/synapse/latest/usage/administration/admin_api/register_api.html), [Matrix Client-Server](https://spec.matrix.org/latest/client-server-api/), [Matrix JS SDK](https://matrix-org.github.io/matrix-js-sdk/), [TOTP RFC 6238](https://www.rfc-editor.org/rfc/rfc6238).

## Operação

- Atualização. Faça backup antes de alterar dependências ou configurações, revise as mudanças e execute `docker compose up --build -d`. A PWA oferece atualização quando há um service worker novo aguardando ativação.
- Backup. Exporte PostgreSQL com `docker compose exec -T database pg_dump -U conecta -Fc conecta > conecta.dump`. Pare o serviço Matrix durante o backup consistente do volume `matrix`. Preserve também `.env` e o arquivo privado de configuração do Synapse em backup restrito. Teste a restauração em outra instância antes de trocar os dados ativos.
- Segurança. Use HTTPS em qualquer hospedagem remota. Restrinja acesso aos volumes, ao Docker e às chaves. O servidor pode observar contas, horários e participantes. As chaves de mensagens residem no navegador e a perda do dispositivo pode deixar mensagens antigas indisponíveis. Auditoria independente, gestão de dispositivos e procedimentos operacionais de LGPD ainda estão pendentes.
- Proprietário. Esta versão não tem cadastro de proprietário nem painel privilegiado. A configuração local fica com quem administra os arquivos e o Docker.

## Testes

```sh
cd backend
python -m pip install -r requirements.txt
python -m pytest -q
```

```sh
cd frontend
npm ci
npm run build
```

O diretório `backend/` contém API e testes, `frontend/` contém interface e PWA, `scripts/` contém instalação e importação de arte, e `.github/workflows/` contém a configuração de CI. O Compose reúne PostgreSQL 17 e Synapse 1.147.1. Veja as versões exatas do frontend em `frontend/package-lock.json` e as dependências diretas do backend em `backend/requirements.txt`.

Bibliotecas centrais e licenças de projeto. React, Vite, FastAPI, SQLAlchemy, Stripe Python e PyOTP usam MIT. TypeScript e Matrix JS SDK usam Apache-2.0. Lucide usa ISC. Synapse usa AGPL-3.0 e PostgreSQL usa a PostgreSQL License. Consulte os avisos das distribuições para dependências transitivas.

O teste de ponta a ponta em `scripts/e2e.cjs` requer Playwright e Chromium. Rode numa instância descartável do Compose. Ele cadastra duas contas, atribui acesso de teste diretamente no banco local e confirma convite e criptografia no navegador. Defina `CONECTA_E2E_DATABASE=descartavel` antes de executar `node scripts/e2e.cjs`. Use `PLAYWRIGHT_MODULE` para informar a localização de uma instalação externa de Playwright.
