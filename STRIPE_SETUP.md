# Configurar Stripe Pix

1. Trabalhe primeiro em um ambiente de teste com um banco exclusivo. Habilite Pix na conta Stripe elegível em reais.
2. No Conecta BR, crie a conta de operação, valide o TOTP e use `docker compose exec app python manage_owner.py seu_usuario` para registrar o proprietário.
3. Em **Administração → Stripe Pix**, selecione **Teste**. Cadastre a Secret Key do sandbox e o segredo de assinatura. As chaves são cifradas no servidor. A interface pede novo TOTP em cada operação.
4. Cadastre o endpoint HTTPS exibido em **Configuração do webhook**. Se estiver usando Stripe CLI local, encaminhe somente os eventos listados para **http://localhost:3000/api/stripe/webhook/test** e salve o segredo gerado pelo CLI nesse ambiente.

```sh
stripe listen --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed,checkout.session.expired --forward-to localhost:3000/api/stripe/webhook/test
```

5. Use **Testar conexão**, confira a conta e a indicação Pix e execute **Sincronizar planos**. Use **Configurar portal** para criar a configuração de cliente. As permissões da chave Stripe precisam incluir cada recurso usado.
6. **Testar checkout** abre um Pix hospedado de diagnóstico sandbox. A sessão diagnóstica fica fora do faturamento do assinante. Para testar ativação de ponta a ponta, ative o gateway de teste e abra um checkout em **Minha assinatura** com uma conta de teste. Complete o Pix no sandbox Stripe, verifique a entrega do webhook assinada e atualize o status local.
7. Após criar o cliente Stripe pelo checkout, use **Pagamentos → Abrir portal Stripe**. Teste os recursos permitidos pela configuração e confira se a conta Stripe é a correta.
8. Valide renovação, reenvio do webhook e expiração em sandbox. Esta versão adota Pix avulso por período de 30 dias. Pix Automático depende de comprovação de suporte e elegibilidade do fluxo de mandato na conta.
9. Antes de uma ativação comercial, revise as lacunas da matriz de requisitos. Use outra instância e configure o webhook `/api/stripe/webhook/live` com seu próprio segredo.

O Compose de produção seleciona o modo de faturamento `live` por padrão. Para um staging HTTPS descartável use `STRIPE_BILLING_MODE=test`. Um evento do outro ambiente não ativa assinaturas.

A configuração legada por variáveis continua usando `/api/stripe/webhook`. Prefira o painel em instalações novas. Cada ambiente deve receber o Signing Secret do seu endpoint, inclusive quando muda do CLI para o Dashboard. A confirmação nunca depende do redirecionamento de sucesso do checkout.

Nenhuma autenticação Stripe, cobrança real ou entrega com Stripe CLI foi validada no ambiente de trabalho. Os testes de webhook locais usam eventos controlados.

Documentação oficial. [Pix](https://docs.stripe.com/payments/pix), [Checkout Sessions](https://docs.stripe.com/api/checkout/sessions/create), [Portal](https://docs.stripe.com/customer-management/integrate-customer-portal), [Webhooks](https://docs.stripe.com/webhooks), [Chaves](https://docs.stripe.com/keys).
