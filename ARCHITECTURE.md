# Arquitetura

- **Navegador**. A interface React usa Matrix JS SDK e Rust Crypto WASM para Megolm. Armazena o estado criptográfico no IndexedDB. As mensagens cifradas passam pelo proxy da aplicação. A PWA pré-armazena recursos estáticos identificados pelo build.
- **API FastAPI**. Cadastro, TOTP, sessão HttpOnly, controles de plano, administração, configuração Stripe e anexos. O proxy exige a sessão verificada e paga e confere o token Matrix contra a sessão. A lista de rotas do proxy bloqueia criação direta de grupos, entrada sem validação e envio de eventos de mensagem em texto aberto.
- **PostgreSQL**. Guarda contas, sessões, cobranças, grupo e convite, credenciais Stripe cifradas, clientes e catálogo por ambiente, preços e anexos opacos. Os limites de criação e armazenamento são conferidos com lock da conta no PostgreSQL. A revisão Alembic `0001` materializa o esquema inicial. O utilitário de migração confere o esquema legado antes de marcar a revisão. O startup mantém a inicialização aditiva para compatibilidade.
- **Synapse**. Homeserver interno com federação desabilitada nas salas criadas pelo app. Mantém dados em volume com SQLite na configuração atual. O Matrix escuta somente a rede privada na configuração Compose padrão.
- **Stripe**. Checkout hospedado em BRL, exclusivamente Pix. O navegador recebe a URL hospedada. A sessão, modo, valor e moeda são conferidos no webhook assinado antes de estender o acesso. As integrações test e live têm endpoints próprios. A associação entre produto, preço e cliente fica na base local.
- **Infraestrutura**. Compose para desenvolvimento. O perfil de produção acrescenta Caddy e TLS e retira o acesso direto à porta do app. O backup preserva banco, volume Matrix e configuração privada.

O código de convite é aleatório e fica persistido como hash. A revogação corta o ingresso via aplicação. O convidado entrega o código com TOTP atual e a API exige a conta exata. Chaves de mensagem e anexos são distribuídas pelos dispositivos Matrix. A tela administrativa apresenta metadados e agregados.

Anexos usam o formato Matrix v2. O cliente cifra o conteúdo e a miniatura, e a chave segue dentro da mensagem Megolm. O endpoint de mídia guarda payload binário e valida a participação ativa na sala. Os registros de mídia vencem em 30 dias e a limpeza roda a cada hora. O temporizador de texto é um atributo dentro da mensagem cifrada e controla a visibilidade na interface.

Referências. [Matrix Client-Server](https://spec.matrix.org/latest/client-server-api/), [Matrix JS SDK](https://matrix-org.github.io/matrix-js-sdk/), [Matrix Encrypt Attachment](https://github.com/matrix-org/matrix-encrypt-attachment), [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238).
