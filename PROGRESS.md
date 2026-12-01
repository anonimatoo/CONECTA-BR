# Progresso do Conecta BR

## Implementado

- Interface responsiva de autenticação e área do assinante, preferências de perfil e cor, ajuda, catálogo e histórico de cobranças.
- Persistência de contas, sessões, cobrança e tentativas. Senhas com Argon2id, segredo TOTP cifrado, QR Code, bloqueio de reuso de código, proteção por origem e limitação de tentativas.
- Conversas individuais privadas via Synapse e Matrix Rust Crypto no navegador. A API de mensagens exige conta com TOTP confirmado e assinatura válida, bloqueia envio de texto aberto e mantém o Synapse dentro da rede privada. Convites individuais para conversa são vinculados ao identificador Matrix do destinatário.
- Checkout Stripe apenas Pix, por período avulso de 30 dias no Basic. Webhook assinado, validação de valor, ambiente e sessão. A confirmação repetida não estende novamente o acesso no teste local.
- PWA com manifesto, ícones de escudo provisórios e aviso de atualização. Instalação com Docker Compose e script PowerShell, importação do logotipo e configuração de CI.

## Pendente de configuração

- Pix na conta Stripe, segredo do endpoint e teste com uma transação oficial do sandbox. Nenhuma validação de sandbox ou produção foi realizada.
- Arquivo original do logotipo para substituir os ícones provisórios.
- Domínio, TLS e configurações operacionais para hospedagem pública.

## Pendente de implementação

- Verificação de e-mail, recuperação de senha e recuperação, rotação e revogação do segundo fator.
- Administração do proprietário, gestão de preços e credenciais no painel, portal de cliente, produtos Stripe persistentes, Pix Automático, estornos e tratamento operacional de divergências de cobranças.
- Comunidade, grupos privados, convites de grupo com reautenticação, Premium e Elite, anexos criptografados, expiração de mensagens, notificações, denúncias, moderação e suporte com chamados.
- Interface de verificação e revogação de dispositivos, cross-signing, backup de chaves, recuperação criptografada, paginação de mensagens e gestão de retenção.
- Migrações Alembic, fila persistente Valkey, exportação e exclusão de dados conforme LGPD, auditoria de segurança, testes de carga e matriz completa de aceitação.

## Verificações

- Quatro testes pytest aprovados. Usaram SQLite temporário para verificar cadastro, TOTP, reuso, logout, bloqueio de acesso, perfil persistido, proteção por origem e autenticação e replay do webhook com assinatura gerada localmente.
- Build TypeScript/Vite e geração dos artefatos PWA aprovados.
- A compilação da imagem completa no Cloud encontrou limite de disco do driver Docker VFS. O teste da aplicação usa a API e o frontend compilado no host com PostgreSQL e Synapse em containers.
- Teste de ponta a ponta aprovado com Chromium, duas sessões separadas, PostgreSQL e Synapse. Cadastro, leitura do segredo de configuração, confirmação TOTP, convite, transmissão com payload Megolm e recebimento do texto descriptografado passaram. A API rejeitou o token Matrix usado com o cookie de outra sessão e bloqueou o envio em texto aberto. O teste preparou um período ativo no banco descartável.
- `npm audit --omit=dev` retornou zero alertas para as dependências de produção do frontend na execução. O resultado não substitui auditoria de segurança da aplicação ou da infraestrutura.
