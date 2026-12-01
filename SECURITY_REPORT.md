# Relatório de segurança

## Controles verificados localmente

- TOTP exige segundo fator e rejeita repetição do código. Senhas usam Argon2id. Os segredos TOTP, Matrix e Stripe são cifrados no banco com Fernet.
- As rotas do proprietário recusam contas comuns. A leitura da configuração não devolve chaves armazenadas. Operações sensíveis usam novo TOTP.
- O proxy Matrix exige sessão válida, plano ativo e token Matrix associado à sessão. As rotas de texto aberto e de administração do Synapse ficam fora da lista exposta.
- Checkout e webhook conferem conta local, moeda, quantia, modo e identificador Stripe. Os testes exercitam armazenamento de chaves e verificação de assinatura local.
- A aplicação define CSP, no-referrer, anti-embutimento e proteção por origem. Não há bibliotecas de rastreamento comercial no frontend.

## Limites de lançamento

- A proteção de chaves Matrix ainda precisa de verificação de dispositivos, cross-signing, alertas, backup e recuperação. Um navegador comprometido, código cliente malicioso ou dispositivo verificado incorretamente pode expor dados. O servidor vê metadados de contas, salas, tráfego e pagamento.
- A exclusão de um texto por temporizador ocorre apenas na apresentação do app. O evento cifrado persiste no Matrix. O prazo de anexos também não elimina backups ou cópias baixadas.
- A API de anexos carrega payloads em memória e no PostgreSQL. Testes de carga e proteção de volume por usuário/IP no proxy devem preceder operação pública.
- A revogação de sessão corta o acesso no proxy, e a gestão de tokens e dispositivos no Synapse ainda precisa de reconciliação.
- A cobrança precisa de estornos, disputas, conciliação, auditoria financeira e validação real em sandbox. Use bancos e origens separados para sandbox e produção.
- E-mail verificado, recuperação de conta, capacitação de moderação, ações LGPD e trilha de auditoria de proprietário continuam pendentes.
- Backups demandam proteção de acesso, chaves separadas e teste de recuperação. Sem auditoria independente de aplicação ou teste profissional de intrusão.

## Infraestrutura

O volume de trabalho tinha 7,9 GB totais e cerca de 1,6 GB livres no início da etapa. PostgreSQL e Synapse juntos ocupavam aproximadamente 635 MB em imagens. Havia cerca de 198 MB de dependências Node locais, 158 MB do ambiente virtual Python, 6,8 MB de frontend compilado e 12 MB de cache npm. O driver VFS cria cópias por camada. O contexto amplo de uma tentativa transferiu 164 MB e contribuiu para o pico de disco. O Dockerfile agora usa estágio Node com sistema de arquivos temporário de build e a lista de exclusão filtra explicitamente dependências, segredos e caches. A imagem Python pré-compilada mediu cerca de 176 MB. Foram limpos somente dependências Node regeneráveis, caches e imagens descartáveis geradas nesta tarefa. Bancos, volumes e código foram preservados.

## Auditoria da integração ao GitHub

A primeira auditoria no CI apontou avisos em cryptography 46.0.3 e Starlette 0.50.0. A atualização para cryptography 50.0.2 e FastAPI 0.165.0 resolveu esses avisos na nova execução local do pip-audit. O Gitleaks verificou todo o histórico a publicar. A única ocorrência inicial era a atribuição vazia da chave Matrix no `.env.example`, revisada e excluída pelo fingerprint exato daquele commit.

A auditoria de dependências e a varredura de segredos cobrem o escopo das bases de vulnerabilidades e assinaturas consultadas. A avaliação de configuração em produção e o inventário de vulnerabilidades das imagens de infraestrutura permanecem pendentes.
