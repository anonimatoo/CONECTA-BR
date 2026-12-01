# Progresso do Conecta BR

## Integrado nesta etapa

- Grupos privados cifrados com limite por plano, convite vinculado à conta, TOTP, revogação de convite e remoção pelo proprietário. Comunidade cifrada com abertura pelo proprietário e acesso de assinantes.
- Anexos no formato Matrix v2, miniaturas de imagens, redução local de JPEG, cota, cancelamento, repetição e retenção de 30 dias. Temporizador de ocultação de textos e revogação de outras sessões da aplicação.
- Área do proprietário com total de contas, assinaturas, grupos e cobranças, listagem de usuários e central Stripe com credenciais separadas, confirmação TOTP, diagnóstico, catálogo, checkout de teste, estado de webhook e portal.
- Docker com serviços separados, build de produção sem dependências de teste, alternativa de compilação em duas etapas, configuração TLS e scripts PowerShell.
- Importador de arte preparado para WebP, ICO, ícones PWA e ícone maskable. A imagem oficial ainda não entrou na árvore de arquivos.

## Situação comercial

O desenvolvimento continua aberto. O [relatório de testes](TEST_REPORT.md) registra apenas execuções observadas. A [matriz de requisitos](REQUIREMENTS_MATRIX.md) detalha a cobertura e as lacunas. Os riscos de implantação constam no [relatório de segurança](SECURITY_REPORT.md).

Pendências principais. Arquivo oficial do logo, validação com Stripe sandbox, Pix Automático conforme elegibilidade, verificação e recuperação de dispositivos, permissões e administração completas de grupos, tratamento de estornos e conciliação, administração completa, privacidade e LGPD, políticas de expurgo, instalação Windows e validação de restauração.

## Integração ao GitHub

O histórico foi enviado à branch `integracao-conecta-br` e está em revisão no [PR #1](https://github.com/anonimatoo/CONECTA-BR/pull/1). A branch `main` recebeu apenas o commit inicial vazio. A revisão Alembic `0001` e a adoção verificada do esquema legado estão disponíveis. As verificações do PR cobrem Docker integral, Chromium, auditoria de dependências, detecção de segredos, validação de migrações e sintaxe PowerShell.
