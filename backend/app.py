import asyncio
import base64
import hashlib
import hmac
import io
import os
import re
import secrets
import time
from contextlib import asynccontextmanager, suppress
from uuid import UUID

import httpx
import pyotp
import qrcode
import stripe
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from cryptography.fernet import Fernet
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import ForeignKey, String, create_engine, delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

ORIGIN = os.environ.get("APP_ORIGIN", "http://localhost:3000").rstrip("/")
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./conecta.db")
MATRIX = os.environ.get("MATRIX_INTERNAL_URL", "").rstrip("/")
MATRIX_SECRET = os.environ.get("MATRIX_REGISTRATION_SECRET", "")
STRIPE_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
WEBHOOK_KEY = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
passwords = PasswordHasher()
unknown_password = passwords.hash(secrets.token_urlsafe())
plans = {"BASIC": 2990, "PREMIUM": 5990, "ELITE": 7999}


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"
    username: Mapped[str] = mapped_column(String(32), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    password: Mapped[str]
    otp: Mapped[str]
    otp_counter: Mapped[int] = mapped_column(default=-1)
    otp_ready: Mapped[bool] = mapped_column(default=False)
    plan: Mapped[str] = mapped_column(default="")
    paid_until: Mapped[int] = mapped_column(default=0)
    matrix_password: Mapped[str | None]
    theme: Mapped[str] = mapped_column(default="vermelho")


class LoginSession(Base):
    __tablename__ = "login_sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(ForeignKey("accounts.username"))
    expires: Mapped[int]
    verified: Mapped[bool] = mapped_column(default=False)
    matrix_digest: Mapped[str | None]
    matrix_token: Mapped[str | None]
    matrix_device: Mapped[str | None]
    matrix_user: Mapped[str | None]


class Charge(Base):
    __tablename__ = "charges"
    id: Mapped[str] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(ForeignKey("accounts.username"))
    plan: Mapped[str]
    amount: Mapped[int]
    status: Mapped[str] = mapped_column(default="pendente")
    created: Mapped[int]
    session_id: Mapped[str | None] = mapped_column(unique=True)
    payment_intent: Mapped[str | None] = mapped_column(unique=True)
    url: Mapped[str | None]


class Attempt(Base):
    __tablename__ = "attempts"
    key: Mapped[str] = mapped_column(primary_key=True)
    count: Mapped[int]
    expires: Mapped[int]


def now():
    return int(time.time())


def digest(value: str):
    return hashlib.sha256(value.encode()).hexdigest()


def vault():
    key = os.environ.get("APP_ENCRYPTION_KEY")
    if not key:
        raise RuntimeError("Configure APP_ENCRYPTION_KEY com uma chave Fernet.")
    return Fernet(key.encode())


def seal(value: str):
    return vault().encrypt(value.encode()).decode()


def unseal(value: str):
    return vault().decrypt(value.encode()).decode()


@asynccontextmanager
async def lifespan(_):
    vault()
    Base.metadata.create_all(engine)
    async def retain():
        while True:
            await asyncio.sleep(3600)
            try:
                await asyncio.to_thread(purge_expired_attachments)
            except Exception:
                import logging
                logging.getLogger(__name__).exception("Falha na limpeza periódica de anexos")
    retention = asyncio.create_task(retain())
    try:
        yield
    finally:
        retention.cancel()
        with suppress(asyncio.CancelledError):
            await retention


app = FastAPI(title="Conecta BR", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.middleware("http")
async def security(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path not in ("/api/stripe/webhook", "/api/stripe/webhook/test", "/api/stripe/webhook/live"):
        if request.headers.get("origin") != ORIGIN:
            return Response(status_code=403)
    response = await call_next(request)
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; "
        "img-src 'self' data: blob:; connect-src 'self'; worker-src 'self' blob:; "
        "media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    )
    if request.url.path.startswith(("/api/", "/_matrix/")):
        response.headers["Cache-Control"] = "no-store"
    return response


def database():
    with Session(engine) as db:
        yield db


def rate_limit(db, key, count, seconds):
    # One statement serializes updates for the same bucket across workers.
    from sqlalchemy import case
    if engine.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    timestamp = now()
    statement = insert(Attempt).values(key=digest(key), count=1, expires=timestamp + seconds)
    used = db.scalar(statement.on_conflict_do_update(index_elements=[Attempt.key], set_={
        "count": case((Attempt.expires <= timestamp, 1), else_=Attempt.count + 1),
        "expires": case((Attempt.expires <= timestamp, timestamp + seconds), else_=Attempt.expires),
    }).returning(Attempt.count))
    db.commit()
    if used > count:
        raise HTTPException(429, "Muitas tentativas. Tente novamente mais tarde.")


def session(request: Request, db: Session = Depends(database)):
    token = request.cookies.get("conecta", "")
    login = db.get(LoginSession, digest(token)) if token else None
    if login is None or login.expires <= now():
        raise HTTPException(401, "Entre na sua conta.")
    return login


def verified(login: LoginSession = Depends(session), db: Session = Depends(database)):
    if not login.verified:
        raise HTTPException(403, "Confirme seu autenticador.")
    return db.get(Account, login.username)


def member(account: Account = Depends(verified)):
    if account.paid_until <= now():
        raise HTTPException(402, "Sua assinatura precisa estar ativa.")
    return account


class Registration(BaseModel):
    username: str = Field(pattern=r"^[a-z][a-z0-9_]{2,31}$")
    email: EmailStr
    name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=12, max_length=128)
    accepted: bool


class Credentials(BaseModel):
    username: str = Field(max_length=32)
    password: str = Field(max_length=128)


class Code(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


def issue_session(db, account, response):
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(digest=digest(token), username=account.username, expires=now() + 43200))
    db.commit()
    response.set_cookie("conecta", token, httponly=True, secure=ORIGIN.startswith("https:"), samesite="strict", max_age=43200)
    return {"enroll": not account.otp_ready}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/register", status_code=201)
def register(body: Registration, request: Request, response: Response, db: Session = Depends(database)):
    rate_limit(db, "register:" + request.client.host, 8, 3600)
    if not body.accepted:
        raise HTTPException(422, "Aceite os termos da instância.")
    account = Account(username=body.username, name=body.name.strip(), email=str(body.email).lower(),
                      password=passwords.hash(body.password), otp=seal(pyotp.random_base32()))
    db.add(account)
    try:
        return issue_session(db, account, response)
    except IntegrityError:
        raise HTTPException(409, "Não foi possível cadastrar essa conta.")


@app.post("/api/login")
def login(body: Credentials, request: Request, response: Response, db: Session = Depends(database)):
    username = body.username.lower()
    rate_limit(db, "login-ip:" + request.client.host, 40, 600)
    rate_limit(db, "login-user:" + username, 10, 600)
    account = db.get(Account, username)
    try:
        valid = passwords.verify(account.password if account else unknown_password, body.password)
    except VerificationError:
        valid = False
    if account is None or not valid:
        raise HTTPException(401, "Usuário ou senha inválidos.")
    return issue_session(db, account, response)


@app.get("/api/otp/enroll")
def enroll(login: LoginSession = Depends(session), db: Session = Depends(database)):
    account = db.get(Account, login.username)
    if account.otp_ready:
        raise HTTPException(409, "O autenticador já está configurado.")
    secret = unseal(account.otp)
    uri = pyotp.TOTP(secret).provisioning_uri(name=account.username, issuer_name="Conecta BR")
    image = io.BytesIO()
    qrcode.make(uri).save(image, format="PNG")
    return {"secret": secret, "qr": "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()}


@app.post("/api/otp")
def verify_otp(body: Code, login: LoginSession = Depends(session), db: Session = Depends(database)):
    rate_limit(db, "otp:" + login.username, 8, 300)
    account = db.get(Account, login.username)
    consume_otp(body.code, account, db)
    login.verified = True
    db.commit()
    return {"ok": True}


def consume_otp(code, account, db):
    counter = now() // 30
    if not pyotp.TOTP(unseal(account.otp)).verify(code, for_time=counter * 30):
        raise HTTPException(401, "Código inválido ou expirado.")
    changed = db.execute(update(Account).where(Account.username == account.username, Account.otp_counter < counter)
                         .values(otp_counter=counter, otp_ready=True)).rowcount
    if changed != 1:
        raise HTTPException(409, "Aguarde o próximo código do seu autenticador.")


@app.post("/api/logout")
async def logout(response: Response, login: LoginSession = Depends(session), db: Session = Depends(database)):
    if MATRIX and login.matrix_token:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                await client.post(MATRIX + "/_matrix/client/v3/logout",
                                  headers={"Authorization": "Bearer " + unseal(login.matrix_token)})
        except httpx.RequestError:
            pass
    db.delete(login)
    db.commit()
    response.delete_cookie("conecta")
    return {"ok": True}


@app.get("/api/sessions")
def list_sessions(account: Account = Depends(verified), db: Session = Depends(database)):
    count = db.scalar(select(func.count()).select_from(LoginSession).where(
        LoginSession.username == account.username, LoginSession.expires > now(), LoginSession.verified.is_(True)))
    return {"active": count}


@app.post("/api/sessions/revoke-others")
def revoke_sessions(body: Code, account: Account = Depends(verified), login: LoginSession = Depends(session),
                    db: Session = Depends(database)):
    rate_limit(db, "revoke-sessions:" + account.username, 8, 300)
    consume_otp(body.code, account, db)
    revoked = db.execute(delete(LoginSession).where(
        LoginSession.username == account.username, LoginSession.digest != login.digest)).rowcount
    db.commit()
    return {"revoked": revoked}


@app.get("/api/me")
def me(account: Account = Depends(verified), db: Session = Depends(database)):
    return {"username": account.username, "name": account.name, "plan": account.plan,
            "paid_until": account.paid_until, "active": account.paid_until > now(),
            "theme": account.theme, "owner": is_owner(db, account)}


class Profile(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    theme: str = Field(pattern=r"^(vermelho|violeta|ciano)$")


@app.put("/api/profile")
def profile(body: Profile, account: Account = Depends(verified), db: Session = Depends(database)):
    account.name = body.name.strip()
    account.theme = body.theme
    db.commit()
    return {"ok": True}


@app.get("/api/plans")
def catalog():
    return plans


class Checkout(BaseModel):
    plan: str
    request_id: UUID


@app.get("/api/billing")
def billing(account: Account = Depends(verified), db: Session = Depends(database)):
    rows = db.scalars(select(Charge).where(Charge.username == account.username)
                      .order_by(Charge.created.desc()).limit(100))
    return [{"plan": row.plan, "amount": row.amount, "status": row.status, "created": row.created} for row in rows]


@app.post("/api/checkout")
def checkout(body: Checkout, account: Account = Depends(verified), db: Session = Depends(database)):
    if body.plan not in plans:
        raise HTTPException(422, "Plano inválido.")
    stripe_key, webhook_key, mode = stripe_credentials(db)
    actual_mode = "live" if stripe_key.startswith(("sk_live_", "rk_live_")) else "test"
    if not stripe_key or not webhook_key or not billing_mode_permits(actual_mode):
        raise HTTPException(503, "O Pix ainda não foi configurado para o ambiente desta instância.")
    rate_limit(db, "checkout:" + account.username, 8, 600)
    charge_id = digest(f"{account.username}:{body.request_id}")
    charge = db.get(Charge, charge_id)
    if charge is None:
        charge = Charge(id=charge_id, username=account.username, plan=body.plan,
                        amount=plans[body.plan], created=now())
        db.add(charge)
        if mode:
            db.add(StripeOrder(charge=charge_id, mode=mode))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            charge = db.get(Charge, charge_id)
            if charge is None:
                raise
    order = db.get(StripeOrder, charge.id)
    if (order.mode if order else None) != mode or charge.plan != body.plan:
        raise HTTPException(409, "Inicie uma nova tentativa de checkout.")
    if charge.url:
        return {"url": charge.url}
    try:
        stripe_client = stripe.StripeClient(stripe_key)
        price = db.get(StripePrice, f"{mode}:{charge.plan}") if mode else None
        item = ({"price": price.price, "quantity": 1} if price and price.cents == charge.amount else
                {"price_data": {"currency": "brl", "unit_amount": charge.amount,
                                "product_data": {"name": "Conecta " + body.plan + " · 30 dias"}}, "quantity": 1})
        buyer = {"customer": customer_for(db, stripe_client, mode, account)} if mode else {"customer_email": account.email}
        result = stripe_client.v1.checkout.sessions.create({
            "mode": "payment", "payment_method_types": ["pix"], **buyer,
            "success_url": ORIGIN + "/?pagamento=retorno", "cancel_url": ORIGIN + "/?pagamento=cancelado",
            "metadata": {"charge_id": charge.id}, "payment_intent_data": {"metadata": {"charge_id": charge.id}},
            "line_items": [item],
        }, options={"idempotency_key": charge.id})
    except stripe.StripeError:
        raise HTTPException(502, "A Stripe não conseguiu iniciar o Pix. Você pode tentar novamente.")
    if not result.url:
        raise HTTPException(502, "A Stripe não devolveu o endereço do Checkout.")
    charge.session_id = result.id
    charge.url = result.url
    db.commit()
    return {"url": result.url}


@app.post("/api/stripe/webhook")
@app.post("/api/stripe/webhook/{mode}")
async def stripe_webhook(request: Request, db: Session = Depends(database), mode: str | None = None):
    if mode and mode not in ("test", "live"):
        raise HTTPException(404)
    stripe_key, webhook_key, _ = stripe_credentials(db, mode) if mode else (STRIPE_KEY, WEBHOOK_KEY, None)
    if not stripe_key or not webhook_key:
        raise HTTPException(503)
    try:
        event = stripe.Webhook.construct_event(await request.body(), request.headers.get("stripe-signature", ""), webhook_key)
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(400, "Assinatura inválida.")
    if bool(event.livemode) != stripe_key.startswith(("sk_live_", "rk_live_")):
        raise HTTPException(400, "Ambiente Stripe incompatível.")
    supported = {"checkout.session.completed", "checkout.session.async_payment_succeeded",
                 "checkout.session.async_payment_failed", "checkout.session.expired"}
    if mode:
        seen = db.get(StripeWebhookStatus, mode)
        if seen:
            seen.seen = now()
        else:
            db.add(StripeWebhookStatus(mode=mode, seen=now()))
        db.commit()
    if event.type not in supported:
        return {"ok": True}
    obj = event.data.object
    charge_id = obj.get("metadata", {}).get("charge_id")
    if not charge_id:
        return {"ok": True}
    charge = db.get(Charge, charge_id, with_for_update=True)
    if charge is None:
        return {"ok": True}
    order = db.get(StripeOrder, charge.id)
    if (order.mode if order else None) != mode:
        raise HTTPException(400, "Ambiente da cobrança incompatível.")
    if not charge.session_id:
        raise HTTPException(503, "A cobrança ainda está sendo registrada.")
    if (obj.id != charge.session_id or obj.get("currency") != "brl"
            or obj.get("amount_total") != charge.amount or obj.get("payment_method_types") != ["pix"]):
        raise HTTPException(400, "Cobrança incompatível.")
    if charge.status == "pago":
        return {"ok": True}
    if obj.get("payment_status") == "paid" and event.type in (
            "checkout.session.completed", "checkout.session.async_payment_succeeded"):
        if billing_mode_permits("live" if event.livemode else "test"):
            account = db.get(Account, charge.username, with_for_update=True)
            account.paid_until = max(account.paid_until, now()) + 30 * 86400
            account.plan = charge.plan
        charge.status = "pago"
        charge.payment_intent = obj.get("payment_intent")
    elif event.type in ("checkout.session.expired", "checkout.session.async_payment_failed"):
        charge.status = "expirado" if event.type.endswith("expired") else "falhou"
    db.commit()
    return {"ok": True}


@app.post("/api/matrix/session")
def matrix_session(account: Account = Depends(member), login: LoginSession = Depends(session),
                         db: Session = Depends(database)):
    if not MATRIX or not MATRIX_SECRET:
        raise HTTPException(503, "O servidor Matrix ainda não foi configurado.")
    if login.matrix_token:
        return {"accessToken": unseal(login.matrix_token), "deviceId": login.matrix_device, "userId": login.matrix_user}
    account = db.get(Account, account.username, with_for_update=True, populate_existing=True)
    db.refresh(login)
    if login.matrix_token:
        return {"accessToken": unseal(login.matrix_token), "deviceId": login.matrix_device, "userId": login.matrix_user}

    with httpx.Client(timeout=15) as client:
        try:
            if not account.matrix_password:
                password = secrets.token_urlsafe(36)
                route = MATRIX + "/_synapse/admin/v1/register"
                nonce_response = client.get(route)
                nonce_response.raise_for_status()
                nonce = nonce_response.json()["nonce"]
                payload = "\x00".join((nonce, account.username, password, "notadmin"))
                mac = hmac.new(MATRIX_SECRET.encode(), payload.encode(), hashlib.sha1).hexdigest()
                registration = client.post(route, json={"nonce": nonce, "username": account.username,
                    "password": password, "admin": False, "mac": mac, "displayname": account.name,
                    "inhibit_login": True})
                registration.raise_for_status()
                account.matrix_password = seal(password)
                db.commit()
                # Serialize concurrent provisioning of this application session after persisting the account.
                db.refresh(login, with_for_update=True)
                if login.matrix_token:
                    return {"accessToken": unseal(login.matrix_token), "deviceId": login.matrix_device, "userId": login.matrix_user}
            matrix_login = client.post(MATRIX + "/_matrix/client/v3/login", json={
                "type": "m.login.password", "identifier": {"type": "m.id.user", "user": account.username},
                "password": unseal(account.matrix_password), "initial_device_display_name": "Conecta BR",
                "refresh_token": False,
            })
            matrix_login.raise_for_status()
        except (httpx.HTTPError, KeyError, ValueError):
            raise HTTPException(502, "Não foi possível iniciar a sessão Matrix.")
    data = matrix_login.json()
    login.matrix_digest = digest(data["access_token"])
    login.matrix_token = seal(data["access_token"])
    login.matrix_device = data["device_id"]
    login.matrix_user = data["user_id"]
    db.commit()
    return {"accessToken": data["access_token"], "deviceId": data["device_id"], "userId": data["user_id"]}


@app.get("/api/contacts")
def contacts(q: str = "", account: Account = Depends(member), db: Session = Depends(database)):
    q = q.lower().removeprefix("@")
    if not re.fullmatch("[a-z0-9_]{3,32}", q):
        return []
    target = db.get(Account, q)
    if target is None or target.username == account.username or target.paid_until <= now() or not target.matrix_password:
        return []
    current = os.environ.get("MATRIX_SERVER_NAME", "conecta.local")
    return [{"name": target.name, "username": target.username, "id": f"@{target.username}:{current}"}]


CLIENT_POST = re.compile(r"(?:keys/(?:upload|query|claim|device_signing/upload|signatures/upload)|"
                         r"user/[^/]+/filter|createRoom|join/[^/]+|rooms/[^/]+/(?:join|leave|forget|read_markers|"
                         r"receipt/[^/]+/[^/]+)|room_keys/version)")
CLIENT_PUT = re.compile(r"(?:sendToDevice/[^/]+/[^/]+|rooms/[^/]+/send/m\.room\.encrypted/[^/]+|"
                        r"user/[^/]+/account_data/[^/]+|user/[^/]+/rooms/[^/]+/account_data/[^/]+|"
                        r"room_keys/keys(?:/[^/]+){0,2}|rooms/[^/]+/redact/[^/]+/[^/]+)")
CLIENT_GET = re.compile(r"(?:sync|joined_rooms|devices(?:/[^/]+)?|pushrules/|"
                        r"room_keys/(?:version(?:/[^/]+)?|keys(?:/[^/]+){0,2})|"
                        r"user/[^/]+/(?:filter/[^/]+|account_data/[^/]+)|keys/changes|capabilities|profile/[^/]+(?:/displayname)?|"
                        r"rooms/[^/]+/(?:messages|members|joined_members|state(?:/[^/]+){0,2}|event/[^/]+))")


@app.api_route("/_matrix/{path:path}", methods=["GET", "POST", "PUT"])
async def matrix_proxy(path: str, request: Request, login: LoginSession = Depends(session),
                       account: Account = Depends(member), db: Session = Depends(database)):
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not MATRIX or not login.matrix_digest or not token or not secrets.compare_digest(login.matrix_digest, digest(token)):
        raise HTTPException(403)
    if path == "client/versions" and request.method == "GET":
        route = path
    else:
        parts = path.split("/", 2)
        if len(parts) != 3 or parts[0:2] != ["client", "v3"]:
            raise HTTPException(404)
        route = parts[2]
        allowed = {"GET": CLIENT_GET, "POST": CLIENT_POST, "PUT": CLIENT_PUT}[request.method]
        if not allowed.fullmatch(route) or any(part in (".", "..") for part in route.split("/")):
            raise HTTPException(403)

    body = b""
    if request.method != "GET":
        async for chunk in request.stream():
            body += chunk
            if len(body) > 1024 * 1024:
                raise HTTPException(413)
    if route == "createRoom":
        import json
        try:
            content = json.loads(body)
            valid = (
                isinstance(content, dict) and content.get("visibility") == "private"
                and content.get("preset") == "trusted_private_chat"
                and content.get("is_direct") is True
                and len(content.get("invite", [])) == 1
                and set(content) <= {"visibility", "preset", "is_direct", "invite", "initial_state", "creation_content"}
                and content.get("creation_content") == {"m.federate": False}
                and content.get("initial_state") == [{"type": "m.room.encryption", "state_key": "",
                                                      "content": {"algorithm": "m.megolm.v1.aes-sha2"}}]
            )
            target_id = content["invite"][0] if valid else ""
            target_name, _, server = target_id.removeprefix("@").partition(":")
            target = db.get(Account, target_name) if server == os.environ.get("MATRIX_SERVER_NAME", "conecta.local") else None
            if not target or target.username == account.username or target.paid_until <= now() or not target.matrix_password:
                raise HTTPException(403, "Contato indisponível.")
        except (AttributeError, TypeError, ValueError, KeyError):
            raise HTTPException(400, "Configuração de conversa inválida.")
    join_route = re.fullmatch(r"(?:join/([^/]+)|rooms/([^/]+)/join)", route)
    if request.method == "POST" and join_route and db.get(Group, join_route[1] or join_route[2]):
        raise HTTPException(403, "Use o código de convite e o autenticador.")
    forwarded = {key: value for key, value in request.query_params.items() if key != "access_token"}
    if route == "sync":
        forwarded["set_presence"] = "offline"
        forwarded["timeout"] = "20000" if forwarded.get("timeout", "").isdigit() else "0"
    db.close()
    from urllib.parse import quote
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            upstream = await client.request(request.method, MATRIX + "/_matrix/" + quote(path, safe="/@!:"),
                                            params=forwarded, content=body,
                                            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        except httpx.HTTPError:
            raise HTTPException(502, "Matrix indisponível.")
    return Response(upstream.content, status_code=upstream.status_code, media_type="application/json")


from groups import Group, community_router, router as group_router

app.include_router(group_router)
app.include_router(community_router)

from stripe_admin import (StripeOrder, StripePrice, StripeWebhookStatus, billing_mode_permits, customer_for, is_owner,
                          router as owner_router, stripe_credentials, subscriber)
app.include_router(owner_router)
app.include_router(subscriber)

from attachments import purge, router as attachment_router
app.include_router(attachment_router)


def purge_expired_attachments():
    with Session(engine) as db:
        purge(db)


static_path = os.environ.get("STATIC_PATH", "")
if static_path:
    app.mount("/", StaticFiles(directory=static_path, html=True), name="frontend")
