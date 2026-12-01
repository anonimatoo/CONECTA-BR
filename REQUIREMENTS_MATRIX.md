# Matriz de requisitos do Conecta BR

Referência ao número da seção do prompt mestre. O status de cada linha se aplica somente aos itens descritos nela. Evidências em [TEST_REPORT.md](TEST_REPORT.md).

| Seções | Requisito | Status | Evidência ou lacuna |
|---|---|---|---|
| 1–2 | Aplicação web, API, persistência e documentação em português | Implementada e testada | Build Vite, pytest e ambiente integrado |
| 1–2 | Plataforma pronta para operação comercial | Pendente | Pendências abaixo e ausência de credenciais |
| 3 | Paleta, interfaces de autenticação e assinante, ícone provisório | Implementada e testada | Frontend e navegação |
| 3, 34 | Arte oficial, máscara PWA e favicon a partir do original | Pendente | Script de conversão pronto, arquivo oficial indisponível |
| 3, 35 | Telas de manutenção e atualização | Parcialmente implementada | Aviso de atualização PWA, tela de manutenção pendente |
| 4–5 | React, TypeScript, Vite, FastAPI, SQLAlchemy, PostgreSQL, Synapse, Matrix Rust e Stripe SDK | Implementada e testada | Stripe SDK verificado localmente, integração externa abaixo |
| 4, 36–37 | Valkey, libs auxiliares, fila persistente e otimizações completas | Pendente | Sem fila distribuída ou componentes acessórios |
| 6, 16 | Catálogo Basic/Premium/Elite em BRL, limites de grupos e cotas | Parcialmente implementada | Preços fixos e limites no servidor. Benefícios e ciclo de mudanças ainda incompletos |
| 7–9 | Chaves sandbox/live cifradas, acesso do proprietário e confirmação TOTP | Implementada e testada | Pytest verifica persistência cifrada, ausência das chaves no GET e replay |
| 7–9 | Identificar conta Stripe, Pix, ativar e diagnosticar, rotação externa | Dependente de credenciais externas | Implementação usa SDK oficial. Teste Stripe exige conta elegível e credenciais |
| 10 | Sincronizar produtos e preços | Dependente de credenciais externas | Operação criada no painel. Sem execução em conta Stripe |
| 11 | Pix mensal avulso e renovação na confirmação | Parcialmente implementada | Extensão local testada. Transação real de sandbox pendente |
| 11 | Pix Automático | Dependente de credenciais externas | Sem implementação de mandato sem confirmação de elegibilidade e suporte da conta |
| 12 | Checkout em BRL e somente Pix, cliente e chave de idempotência | Dependente de credenciais externas | Checkout hospedado e cliente implementados, exigem a Stripe |
| 13, 16 | Saldo temporal, histórico, vencimento na API, nova cobrança e reativação | Parcialmente implementada | Estado por validade e histórico. Sem todos os estados comerciais e conciliação |
| 14 | Verificação de assinatura e replay de webhook | Implementada e testada | Pytest com assinatura local e eventos controlados |
| 14 | Entrega Stripe, observabilidade, estornos e disputas | Parcialmente implementada | Indicador de entrega assinada. Estornos, disputas e auditoria de entrega pendentes |
| 15 | Configuração e sessão do portal Stripe | Dependente de credenciais externas | Portal por cliente e ambiente implementado, validação externa pendente |
| 17 | Cadastro, login, sessão e aceitação inicial de termos | Implementada e testada | Pytest e E2E |
| 17, 42 | Verificar e-mail, recuperar senha, política publicada, fluxo LGPD | Pendente | Sem SMTP, recuperação, exportação ou eliminação sujeita à retenção |
| 18 | TOTP RFC 6238, QR, chave manual, step-up e proteção contra reutilização | Implementada e testada | Cadastro e operações sensíveis com TOTP |
| 18 | Códigos de recuperação, rotação e revogação de autenticador | Pendente | Sem recuperação segura para perda do segundo fator |
| 19, 22 | Mensagens individuais Megolm e identificação de remetente | Implementada e testada | Dois contextos Chromium e Synapse reais. Proxy rejeita texto aberto e token de outra sessão |
| 19, 31 | Cross-signing, verificação de dispositivos, alertas e backup de chaves | Pendente | SDK criptográfico inicializado, gestão de confiança e recuperação pendentes |
| 20 | Ausência de rastreadores, CSP, metadados reduzidos e presença offline | Parcialmente implementada | Controles técnicos básicos. Sem política individual de presença e leitura |
| 20, 27 | Nome de exibição, privacidade de perfil, avatar, bio e EXIF | Parcialmente implementada | Nome editável e busca exata. Sem visibilidade individual, avatar ou controle independente de EXIF |
| 21 | Comunidade cifrada para assinantes | Implementada e testada | E2E com dois usuários, abertura pelo proprietário com TOTP e troca cifrada |
| 21 | Moderação e gestão da comunidade | Pendente | Sem papéis de moderação e fluxo de denúncias |
| 22, 29 | Lista de conversas e tela individual no desktop e celular | Implementada e testada | Chromium com dois tamanhos |
| 22 | Bloquear, denunciar, silenciar e pesquisar conversas | Pendente | Sem interface ou API específica |
| 23 | Grupo cifrado, nome, descrição, proprietário, limite por plano | Parcialmente implementada | Criação, lista e política servidor. Foto, edição, outras funções e permissões pendentes |
| 23 | Participantes, remover e convidar | Parcialmente implementada | Listagem e remoção pelo proprietário. Transferência, papéis e encerramento pendentes |
| 24 | Código de convite de uso único, conta, expiração, TOTP e revogação | Parcialmente implementada | Controle de entrada no proxy e API. Avisos push e exposição externa pendentes |
| 25 | Temporizador com contagem regressiva | Parcialmente implementada | Ocultação na interface baseada no prazo cifrado. Sem redaction, visualização única ou expurgo Matrix |
| 26 | Anexos cifrados, upload, download e cota | Parcialmente implementada | Biblioteca Matrix v2. Envio como arquivo, sem player embutido nem validação de carga |
| 26 | Miniatura, compressão, repetir, cancelar e retenção de anexo | Parcialmente implementada | Miniatura JPEG, otimização JPEG, retry idempotente e TTL. Matriz de arquivos incompleta |
| 28 | Temas e cores | Parcialmente implementada | Três cores persistidas, sem editor de todos os tokens e temas do mestre |
| 29 | Rotas e telas de comunidade, contatos, grupos, convites, perfil, assinatura e segurança | Parcialmente implementada | Fluxos disponíveis no painel e nas conversas. Telas dedicadas e restantes pendentes |
| 30 | Painel do proprietário, resumo, contas, planos e totais de pagamento | Parcialmente implementada | Leitura e configuração Stripe. Painel amplo de gestão ainda pendente |
| 30, 32 | Denúncias, moderação, auditoria de ações e suporte por chamados | Pendente | Ajuda estática disponível. Sem fluxo de denúncias e chamados |
| 33 | Avisos de convite e notificações discretas | Parcialmente implementada | Lista de convites na interface. Push e preferências pendentes |
| 34–35 | PWA, service worker, atualização | Parcialmente implementada | Build produz manifesto e service worker. Instalação e atualização entre versões não verificadas |
| 36 | Desempenho, virtualização, paginação, limites e limpeza | Parcialmente implementada | Carregamento Matrix sob demanda e cota de anexos. Sem teste de carga |
| 37–39 | Esquema e configuração | Parcialmente implementada | Tabelas relacionais, volumes e .env.example. Revisão inicial Alembic e compatibilidade com o esquema legado |
| 40 | Windows 11, instalação, operação, diagnóstico, backup e recuperação | Implementada e não testada | Scripts PowerShell presentes. Windows e restauração não executados |
| 40–41 | Build em etapas, Compose e TLS | Parcialmente implementada | O runtime pré-compilado iniciou e serviu HTML. TLS depende de domínio e validação |
| 40–41 | Build integral no ambiente Cloud com VFS | Bloqueada por infraestrutura | Driver VFS esgotou o espaço local. A compilação integral passou no runner do GitHub Actions |
| 40 | Exportar e restaurar banco PostgreSQL | Implementada e testada | Dump e restauração confirmados em banco novo no Linux. PowerShell e Synapse pendentes |
| 41 | Segredos, sessão, políticas HTTP, proxy privado e observabilidade | Parcialmente implementada | Controles básicos testados. Auditoria externa, migração de chave e hardening pendentes |
| 42 | Exportação, exclusão, retenção legal e termos públicos | Pendente | Retenção técnica de anexos separada dos registros financeiros |
| 43–44 | Suíte unitária, E2E, CI e testes de segurança | Parcialmente implementada | CI declarada, testes locais disponíveis. Cobertura integral e CI remota pendentes |
| 45–46 | Manual, arquitetura, guias, licenças e custos | Parcialmente implementada | Documentação de desenvolvimento. Custos reais dependem de hospedagem e Stripe |
| 47–49 | Critérios de aceitação, pacote e relatório | Parcialmente implementada | Zíper conferido e resultados registrados. Aceitação comercial em aberto |
