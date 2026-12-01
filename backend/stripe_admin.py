"""Owner-only Stripe settings. Secrets stay encrypted in the database."""
from typing import Literal
import os

import stripe
from fastapi import APIRouter, Depends, HTTPException
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app import (Account, Base, Charge, Code, ORIGIN, consume_otp, database, now, plans,
                 rate_limit, seal, unseal, verified)

router = APIRouter(prefix="/api/owner")
Mode = Literal["test", "live"]
WEBHOOK_EVENTS = ["checkout.session.completed", "checkout.session.async_payment_succeeded",
                  "checkout.session.async_payment_failed", "checkout.session.expired"]


class Owner(Base):
    __tablename__ = "platform_owner"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str]


class Gateway(Base):
    __tablename__ = "stripe_gateways"
    mode: Mapped[str] = mapped_column(primary_key=True)
    key: Mapped[str]
    webhook: Mapped[str]
    stripe_account: Mapped[str | None]
    pix_status: Mapped[str | None]
    checked: Mapped[int | None]


class GatewaySelection(Base):
    __tablename__ = "stripe_gateway_selection"
    id: Mapped[int] = mapped_column(primary_key=True)
    mode: Mapped[str | None]


class StripeOrder(Base):
    __tablename__ = "stripe_order_modes"
    charge: Mapped[str] = mapped_column(primary_key=True)
    mode: Mapped[str]


class Keys(Code):
    secret_key: SecretStr
    webhook_secret: SecretStr


def is_owner(db, account):
    registered = db.get(Owner, 1)
    return registered is not None and registered.username == account.username


def owner(account: Account = Depends(verified), db: Session = Depends(database)):
    if not is_owner(db, account):
        raise HTTPException(403, "Acesso reservado ao proprietário.")
    return account


def current(db):
    selection = db.get(GatewaySelection, 1)
    return db.get(Gateway, selection.mode) if selection and selection.mode else None


def billing_mode_permits(mode):
    configured = os.environ.get("STRIPE_BILLING_MODE", "")
    return not configured or configured == mode


def stripe_credentials(db, mode=None):
    from app import STRIPE_KEY, WEBHOOK_KEY
    record = db.get(Gateway, mode) if mode else current(db)
    if record:
        return unseal(record.key), unseal(record.webhook), record.mode
    if not mode and db.get(GatewaySelection, 1) is None and STRIPE_KEY and WEBHOOK_KEY:
        return STRIPE_KEY, WEBHOOK_KEY, None
    return "", "", None


def confirm(body, actor, db):
    rate_limit(db, "owner-step:" + actor.username, 8, 300)
    consume_otp(body.code, actor, db)


def inspect_gateway(gateway):
    client = stripe.StripeClient(unseal(gateway.key))
    try:
        account = client.v1.accounts.retrieve_current()
        configs = client.v1.payment_method_configurations.list({"limit": 20})
        pix = [item["pix"] for item in configs.auto_paging_iter() if item.get("active") and item.get("pix")]
    except stripe.StripeError as error:
        raise HTTPException(502, "A Stripe rejeitou a consulta. Verifique a chave, a rede e as permissões.") from error
    gateway.stripe_account = account.id
    gateway.checked = now()
    gateway.pix_status = "habilitado" if any(item.get("available") and
        item.get("display_preference", {}).get("value") == "on" for item in pix) else "não confirmado"


@router.get("")
def dashboard(actor: Account = Depends(owner), db: Session = Depends(database)):
    from groups import Group
    rows = db.execute(select(Charge.status, func.count(), func.sum(Charge.amount)).group_by(Charge.status))
    return {"users": db.scalar(select(func.count()).select_from(Account)),
            "active": db.scalar(select(func.count()).select_from(Account).where(Account.paid_until > now())),
            "groups": db.scalar(select(func.count()).select_from(Group)),
            "payments": [{"status": status, "count": count, "cents": cents} for status, count, cents in rows],
            "plans": plans}


@router.get("/users")
def users(actor: Account = Depends(owner), db: Session = Depends(database)):
    return [{"username": item.username, "plan": item.plan, "paid_until": item.paid_until}
            for item in db.scalars(select(Account).order_by(Account.username).limit(200))]


@router.get("/stripe")
def stripe_status(actor: Account = Depends(owner), db: Session = Depends(database)):
    selected = current(db)
    return {"active": selected.mode if selected else None,
            "webhook_events": WEBHOOK_EVENTS,
            "modes": [{"mode": mode, "configured": bool(item), "account": item.stripe_account if item else None,
                       "checked": item.checked if item else None, "pix": item.pix_status if item else None,
                       "webhook_seen": seen.seen if (seen := db.get(StripeWebhookStatus, mode)) else None,
                       "portal": db.get(StripePortal, mode) is not None,
                       "webhook_url": f"{ORIGIN}/api/stripe/webhook/{mode}"}
               for mode in ("test", "live") for item in [db.get(Gateway, mode)]]}


@router.put("/stripe/{mode}")
def set_keys(mode: Mode, body: Keys, actor: Account = Depends(owner), db: Session = Depends(database)):
    key = body.secret_key.get_secret_value().strip()
    webhook = body.webhook_secret.get_secret_value().strip()
    if not key.startswith((f"sk_{mode}_", f"rk_{mode}_")) or not webhook.startswith("whsec_") or len(key) < 20 or len(webhook) < 20:
        raise HTTPException(422, "Use credenciais Stripe do ambiente selecionado.")
    confirm(body, actor, db)
    gateway = db.get(Gateway, mode)
    if gateway is None:
        gateway = Gateway(mode=mode, key=seal(key), webhook=seal(webhook))
        db.add(gateway)
    else:
        if gateway.stripe_account:
            try:
                account_id = stripe.StripeClient(key).v1.accounts.retrieve_current().id
            except stripe.StripeError as error:
                raise HTTPException(502, "Não foi possível verificar a chave substituta.") from error
            if account_id != gateway.stripe_account:
                raise HTTPException(409, "A chave substituta precisa pertencer à conta Stripe cadastrada.")
        gateway.key, gateway.webhook = seal(key), seal(webhook)
        gateway.checked = gateway.pix_status = None
    selection = db.get(GatewaySelection, 1)
    if selection and selection.mode == mode:
        selection.mode = None
    db.commit()
    return {"ok": True}


@router.post("/stripe/{mode}/{action}")
def change_gateway(mode: Mode, action: Literal["testar", "ativar", "desativar", "desconectar"], body: Code,
                   actor: Account = Depends(owner), db: Session = Depends(database)):
    confirm(body, actor, db)
    selection = db.get(GatewaySelection, 1, with_for_update=True)
    gateway = db.get(Gateway, mode, with_for_update=True)
    if not gateway:
        raise HTTPException(404, "Salve as credenciais primeiro.")
    if action in ("testar", "ativar"):
        inspect_gateway(gateway)
    if action in ("ativar", "desativar", "desconectar") and selection is None:
        selection = GatewaySelection(id=1, mode=None)
        db.add(selection)
    if action == "ativar":
        if not billing_mode_permits(mode):
            raise HTTPException(409, "Este modo não pode faturar na instância atual.")
        if gateway.pix_status != "habilitado":
            db.commit()
            raise HTTPException(409, "A Stripe ainda não confirmou Pix habilitado para esta chave.")
        selection.mode = mode
    if action in ("desativar", "desconectar") and selection.mode == mode:
        selection.mode = None
    if action == "desconectar":
        if db.scalar(select(func.count()).select_from(StripeOrder).join(Charge, Charge.id == StripeOrder.charge)
                     .where(StripeOrder.mode == mode, Charge.status == "pendente")):
            raise HTTPException(409, "Ainda existem cobranças pendentes neste ambiente.")
        if db.scalar(select(func.count()).select_from(StripeCustomer).where(StripeCustomer.key.like(f"{mode}:%"))):
            raise HTTPException(409, "Desative o gateway para preservar os clientes vinculados.")
        db.execute(StripePrice.__table__.delete().where(StripePrice.key.like(f"{mode}:%")))
        portal = db.get(StripePortal, mode)
        if portal:
            db.delete(portal)
        db.delete(gateway)
    db.commit()
    return {"ok": True}


class StripePrice(Base):
    __tablename__ = "stripe_catalog_prices"
    key: Mapped[str] = mapped_column(primary_key=True)
    price: Mapped[str]
    cents: Mapped[int]


class StripeCustomer(Base):
    __tablename__ = "stripe_customers"
    key: Mapped[str] = mapped_column(primary_key=True)
    customer: Mapped[str]


class StripePortal(Base):
    __tablename__ = "stripe_portals"
    mode: Mapped[str] = mapped_column(primary_key=True)
    configuration: Mapped[str]


class StripeWebhookStatus(Base):
    __tablename__ = "stripe_webhook_status"
    mode: Mapped[str] = mapped_column(primary_key=True)
    seen: Mapped[int]


def customer_for(db, client, mode, account):
    key = f"{mode}:{account.username}"
    mapping = db.get(StripeCustomer, key)
    if mapping:
        return mapping.customer
    db.get(Account, account.username, with_for_update=True)
    mapping = db.get(StripeCustomer, key)
    if mapping:
        return mapping.customer
    customer = client.v1.customers.create({"email": account.email},
                                          options={"idempotency_key": f"conecta-customer-{key}"})
    db.add(StripeCustomer(key=key, customer=customer.id))
    db.commit()
    return customer.id


def new_price(client, mode, plan, cents):
    product = client.v1.products.create({"name": "Conecta " + plan},
                                        options={"idempotency_key": f"conecta-product-{mode}-{plan}"})
    price = client.v1.prices.create({"product": product.id, "currency": "brl", "unit_amount": cents},
                                    options={"idempotency_key": f"conecta-price-{mode}-{plan}-{cents}"})
    return price.id


@router.post("/stripe/{mode}/config/{action}")
def configure_stripe(mode: Mode, action: Literal["sincronizar", "portal", "checkout"], body: Code,
                     actor: Account = Depends(owner), db: Session = Depends(database)):
    confirm(body, actor, db)
    gateway = db.get(Gateway, mode, with_for_update=True)
    if not gateway:
        raise HTTPException(404, "Salve as credenciais primeiro.")
    client = stripe.StripeClient(unseal(gateway.key))
    response = {"ok": True}
    try:
        if action == "sincronizar":
            for plan, cents in plans.items():
                key = f"{mode}:{plan}"
                record = db.get(StripePrice, key)
                if record is None:
                    db.add(StripePrice(key=key, price=new_price(client, mode, plan, cents), cents=cents))
        elif action == "portal":
            if db.get(StripePortal, mode) is None:
                config = client.v1.billing_portal.configurations.create({
                    "default_return_url": ORIGIN + "/?pagamento=retorno",
                    "features": {"invoice_history": {"enabled": True},
                                 "customer_update": {"enabled": True, "allowed_updates": ["email", "name"]}},
                }, options={"idempotency_key": f"conecta-portal-{mode}"})
                db.add(StripePortal(mode=mode, configuration=config.id))
        else:
            if mode != "test":
                raise HTTPException(422, "O diagnóstico de checkout está disponível somente no sandbox.")
            checkout = client.v1.checkout.sessions.create({
                "mode": "payment", "payment_method_types": ["pix"],
                "success_url": ORIGIN + "/", "cancel_url": ORIGIN + "/",
                "line_items": [{"quantity": 1, "price_data": {"currency": "brl", "unit_amount": 2990,
                    "product_data": {"name": "Diagnóstico Conecta BR (sandbox)"}}}],
            })
            response["url"] = checkout.url
    except stripe.StripeError as error:
        raise HTTPException(502, "A Stripe rejeitou a configuração. Verifique as permissões e o Pix.") from error
    db.commit()
    return response


subscriber = APIRouter(prefix="/api")


@subscriber.post("/portal")
def open_portal(account: Account = Depends(verified), db: Session = Depends(database)):
    gateway = current(db)
    portal = db.get(StripePortal, gateway.mode) if gateway else None
    customer = db.get(StripeCustomer, f"{gateway.mode}:{account.username}") if gateway else None
    if not portal or not customer:
        raise HTTPException(409, "O portal exige uma configuração ativa e um cliente cadastrado na Stripe.")
    try:
        session = stripe.StripeClient(unseal(gateway.key)).v1.billing_portal.sessions.create({
            "customer": customer.customer, "configuration": portal.configuration,
            "return_url": ORIGIN + "/?pagamento=retorno",
        })
    except stripe.StripeError as error:
        raise HTTPException(502, "Não foi possível abrir o portal Stripe.") from error
    return {"url": session.url}
