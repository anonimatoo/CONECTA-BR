"""Authenticated storage for Matrix encrypted attachment payloads."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import ForeignKey, LargeBinary, delete, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from starlette.concurrency import run_in_threadpool

from app import Account, Base, LoginSession, database, member, now, rate_limit, session
from groups import matrix_action, room_path

router = APIRouter(prefix="/api/attachments")
LIMITS = {"BASIC": (25, 500), "PREMIUM": (50, 2000), "ELITE": (100, 5000)}
DAY = 86400


class Attachment(Base):
    __tablename__ = "encrypted_attachments"
    id: Mapped[str] = mapped_column(primary_key=True)
    room: Mapped[str]
    owner: Mapped[str] = mapped_column(ForeignKey("accounts.username"), index=True)
    size: Mapped[int]
    expires: Mapped[int] = mapped_column(index=True)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)


def check_room(login, room):
    if len(room) > 255 or not room.startswith("!") or "/" in room:
        raise HTTPException(422, "Identificador de sala inválido.")
    result = matrix_action(login, "GET", room_path(room) + "/joined_members")
    if login.matrix_user not in result["joined"]:
        raise HTTPException(404, "Sala indisponível.")


def purge(db):
    db.execute(delete(Attachment).where(Attachment.expires <= now()))
    db.commit()


def persist(db, login, identifier, room, payload):
    account = db.get(Account, login.username, with_for_update=True, populate_existing=True)
    max_size, quota = (value * 1_000_000 for value in LIMITS.get(account.plan, (0, 0)))
    if account.paid_until <= now() or len(payload) > max_size:
        raise HTTPException(413, "O tamanho excede o limite do plano.")
    existing = db.get(Attachment, identifier)
    if existing:
        if existing.owner != account.username or existing.room != room or existing.ciphertext != payload:
            raise HTTPException(409, "Identificador de envio já utilizado.")
        if existing.expires <= now():
            raise HTTPException(410, "Arquivo expirado. Inicie outro envio.")
        return
    used = db.scalar(select(func.coalesce(func.sum(Attachment.size), 0)).where(
        Attachment.owner == account.username, Attachment.expires > now()))
    if used + len(payload) > quota:
        raise HTTPException(413, "A conta atingiu sua cota de armazenamento.")
    db.add(Attachment(id=identifier, room=room, owner=account.username, size=len(payload),
                      expires=now() + 30 * DAY, ciphertext=payload))
    db.commit()


@router.put("/{identifier}")
async def upload(identifier: UUID, room: str, request: Request, account: Account = Depends(member),
                 login: LoginSession = Depends(session), db: Session = Depends(database)):
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Envie somente o payload cifrado.")
    await run_in_threadpool(rate_limit, db, "media:" + account.username, 24, 300)
    await run_in_threadpool(check_room, login, room)
    limit = LIMITS.get(account.plan, (0, 0))[0] * 1_000_000
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > limit:
            raise HTTPException(413, "O arquivo excede o tamanho permitido.")
        data.extend(chunk)
    if not data:
        raise HTTPException(422, "Arquivo vazio.")
    await run_in_threadpool(persist, db, login, str(identifier), room, bytes(data))
    return {"id": str(identifier)}


@router.get("/{identifier}")
def download(identifier: UUID, account: Account = Depends(member), login: LoginSession = Depends(session),
             db: Session = Depends(database)):
    item = db.get(Attachment, str(identifier))
    if not item or item.expires <= now():
        raise HTTPException(404, "Arquivo indisponível.")
    check_room(login, item.room)
    return Response(item.ciphertext, media_type="application/octet-stream",
                    headers={"Content-Disposition": "attachment"})
