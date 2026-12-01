# Relatório de testes

## Ambiente

Linux Cloud, Python 3.12, Node 24, Chromium, PostgreSQL 17 e Synapse 1.147.1. Os cenários de pagamento automatizados usam eventos locais controlados. O E2E usa uma instância de teste e prepara a assinatura das contas de teste diretamente na base.

| Verificação | Resultado |
|---|---|
| Pytest | Sete cenários aprovados, incluindo cadastro e TOTP, proteção por origem, perfil, assinaturas de webhook, reenvio, isolamento dos modos, chaves do proprietário e limite Basic |
| TypeScript e Vite | Build e geração dos artefatos PWA concluídos. O Vite aponta o arquivo de logo ausente e o tamanho do código Matrix |
| Mensagens no Matrix | Dois contextos Chromium receberam e decifraram texto. O corpo enviado à rede usa Megolm. O proxy bloqueou texto aberto e token Matrix usado com a sessão de outra conta |
| Grupos e convites | Basic impedido de criar grupos. Premium impedido de criar o segundo grupo. Código de convite recusado para outra conta e em nova tentativa depois de consumido |
| Proprietário, comunidade e temporizador | A API negou a conta comum. O proprietário autenticado abriu a comunidade e outro assinante recebeu texto cifrado. O texto temporizado desapareceu da interface no prazo |
| Responsividade | Mensagens em desktop de 1280 px e celular de 430 px. Área autenticada sem rolagem horizontal no tablet de 768 px |
| Anexos | Payload do arquivo enviado ao servidor diferente dos bytes originais. A outra conta recebeu e baixou uma cópia idêntica após a decifragem |
| Docker integral em uma execução | Tentativas com Bookworm e Alpine esgotaram o espaço em disco. A repetição após reduzir o contexto e usar montagens temporárias também falhou ao preparar o snapshot Node no driver VFS |
| Build Docker com frontend pré-compilado | Imagem da aplicação de cerca de 176 MB gerada, configurada para executar com UID/GID 10001 |
| Inicialização em container | A primeira imagem montada com frontend pré-compilado iniciou com PostgreSQL e Synapse, respondeu 200 em `/api/health` e serviu o HTML. A segunda imagem foi construída, mas a criação do container esgotou o espaço VFS |
| Backup PostgreSQL | `pg_dump` e `pg_restore --exit-on-error` no Linux Cloud concluídos em banco novo, onde foram confirmadas 16 tabelas |
| Importação de logo | Cópia original preservada byte a byte, PNGs medidos e ICO com quatro tamanhos conferido usando um arquivo de teste. Arte oficial indisponível |
| Configuração local e produção | `docker compose config --quiet` aprovou os arquivos. A configuração TLS não foi executada em domínio real |
| Dependências npm de produção | `npm audit --package-lock-only --omit=dev` reportou zero alertas no registro consultado |
| Stripe sandbox, Stripe CLI e produção | Pendente de credenciais externas |
| Windows 11, backup, restauração e atualização entre versões | Scripts entregues. Execução nessas condições pendente |
| Rotatividade de chaves, fotos e miniaturas, cotas sob concorrência, papéis, auditoria de carga | Sem cobertura E2E integral |

Nenhuma aprovação comercial foi atribuída a um cenário pendente. O aviso de depreciação do transporte de testes Starlette e os avisos de build Vite foram observados.

## Integração ao GitHub

- Sete testes da API repetidos com FastAPI 0.165.0, Starlette 1.10.0 e cryptography 50.0.2. A nova auditoria de dependências Python reportou zero vulnerabilidades conhecidas no índice consultado.
- A suíte E2E local foi repetida com Chromium, PostgreSQL e Synapse. Passaram conversas, anexos, cotas de grupo, convites, proprietário, comunidade, temporizador e viewport de tablet.
- A revisão Alembic `0001` passou em PostgreSQL vazio e em uma cópia descartável do esquema legado. `alembic check` confirmou ausência de divergências. Um esquema SQLite divergente foi recusado sem gravar a tabela de controle de versão.
- Gitleaks 8.30.0 auditou o histórico antes do envio. Um falso positivo em uma variável vazia do exemplo foi revisado e registrado por fingerprint.
- No CI inicial, o build Docker integral passou e a instalação do navegador falhou por incompatibilidade do Playwright com Ubuntu 26.04. O workflow foi fixado em Ubuntu 24.04. O acompanhamento das verificações está no [PR #1](https://github.com/anonimatoo/CONECTA-BR/pull/1/checks).
