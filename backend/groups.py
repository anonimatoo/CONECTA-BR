"""Membership policy for encrypted Matrix groups."""
from urllib.parse import quote
import secrets

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app import (Account, Base, Code, LoginSession, MATRIX, consume_otp, database,
                 digest, member, now, rate_limit, session, unseal)

router = APIRouter(prefix="/api/groups")
GROUP_LIMITS = {"PREMIUM": (1, 100), "ELITE": (3, 300)}
ENCRYPTION = {"type": "m.room.encryption", "state_key": "",
              "content": {"algorithm": "m.megolm.v1.aes-sha2",
                          "rotation_period_ms": 604800000, "rotation_period_msgs": 100}}


class Group(Base):
    __tablename__ = "private_groups"
    room: Mapped[str] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(ForeignKey("accounts.username"), index=True)
    name: Mapped[str]
    description: Mapped[str]


class GroupInvite(Base):
    __tablename__ = "group_invites"
    code_digest: Mapped[str] = mapped_column(primary_key=True)
    room: Mapped[str] = mapped_column(ForeignKey("private_groups.room"), index=True)
    username: Mapped[str] = mapped_column(ForeignKey("accounts.username"), index=True)
    created: Mapped[int]
    expires: Mapped[int]
    status: Mapped[str]


class GroupDetails(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=500)


class InviteBody(BaseModel):
    username: str = Field(pattern=r"^[a-z][a-z0-9_]{2,31}$")


class AcceptBody(Code):
    invitation: str = Field(min_length=30, max_length=64)


def matrix_action(login, method, route, body=None):
    if not MATRIX or not login.matrix_token:
        raise HTTPException(409, "Abra a área de conversas para iniciar o Matrix.")
    try:
        with httpx.Client(timeout=12) as client:
            result = client.request(method, MATRIX + "/_matrix/client/v3/" + route,
                                    json=body, headers={"Authorization": "Bearer " + unseal(login.matrix_token)})
            result.raise_for_status()
            return result.json()
    except httpx.HTTPStatusError as error:
        if error.response.status_code in (403, 404):
            raise HTTPException(404, "Sala ou operação indisponível.") from error
        raise HTTPException(502, "O Matrix não confirmou a operação.") from error
    except httpx.HTTPError as error:
        raise HTTPException(502, "O Matrix não confirmou a operação.") from error


def room_path(room):
    return "rooms/" + quote(room, safe="")


def require_owner(db, room, account):
    group = db.get(Group, room, with_for_update=True)
    if group is None or group.owner != account.username:
        raise HTTPException(404, "Grupo indisponível.")
    return group


@router.get("")
def list_groups(account: Account = Depends(member), db: Session = Depends(database)):
    owned = db.scalars(select(Group).where(Group.owner == account.username))
    invitations = db.execute(select(GroupInvite, Group).join(Group).where(
        GroupInvite.username == account.username, GroupInvite.status == "pendente", GroupInvite.expires > now()))
    return {"owned": [{"room": group.room, "name": group.name, "description": group.description} for group in owned],
            "invitations": [{"name": group.name, "expires": invite.expires} for invite, group in invitations]}


@router.post("")
def create_group(body: GroupDetails, account: Account = Depends(member),
                 login: LoginSession = Depends(session), db: Session = Depends(database)):
    rate_limit(db, "groups:" + account.username, 8, 600)
    account = db.get(Account, login.username, with_for_update=True, populate_existing=True)
    limit, _ = GROUP_LIMITS.get(account.plan, (0, 0))
    count = db.scalar(select(func.count()).select_from(Group).where(Group.owner == account.username))
    if account.paid_until <= now() or count >= limit:
        raise HTTPException(403, "O plano atingiu o limite de grupos próprios.")
    if not body.name.strip():
        raise HTTPException(422, "Informe o nome do grupo.")
    result = matrix_action(login, "POST", "createRoom", {
        "visibility": "private", "preset": "private_chat", "name": body.name.strip(),
        "topic": body.description, "creation_content": {"m.federate": False},
        "power_level_content_override": {"invite": 100}, "initial_state": [ENCRYPTION],
    })
    group = Group(room=result["room_id"], owner=account.username, name=body.name.strip(), description=body.description)
    db.add(group)
    db.commit()
    return {"room": group.room, "name": group.name, "description": group.description}


@router.get("/{room}/members")
def members(room: str, account: Account = Depends(member), login: LoginSession = Depends(session),
            db: Session = Depends(database)):
    require_owner(db, room, account)
    rows = matrix_action(login, "GET", room_path(room) + "/joined_members")["joined"]
    pending = db.scalars(select(GroupInvite).where(GroupInvite.room == room,
                         GroupInvite.status == "pendente", GroupInvite.expires > now()))
    return {"members": [{"id": key, "name": value.get("display_name") or key} for key, value in rows.items()],
            "pending": [{"id": value.code_digest, "username": value.username} for value in pending]}


@router.post("/{room}/invites")
def invite_user(room: str, body: InviteBody, account: Account = Depends(member),
                login: LoginSession = Depends(session), db: Session = Depends(database)):
    rate_limit(db, "group-invites:" + account.username, 30, 600)
    require_owner(db, room, account)
    target = db.get(Account, body.username)
    if not target or target.username == account.username or not target.matrix_password or target.paid_until <= now():
        raise HTTPException(404, "Conta indisponível para convite.")
    joined = matrix_action(login, "GET", room_path(room) + "/joined_members")["joined"]
    server = login.matrix_user.split(":", 1)[1]
    recipient = f"@{target.username}:{server}"
    if recipient in joined:
        raise HTTPException(409, "Esta conta já faz parte do grupo.")
    pending = list(db.scalars(select(GroupInvite).where(GroupInvite.room == room,
        GroupInvite.status.in_(("pendente", "aceito")), GroupInvite.expires > now())))
    pending_users = {item.username for item in pending if f"@{item.username}:{server}" not in joined}
    _, capacity = GROUP_LIMITS.get(account.plan, (0, 0))
    if len(joined) + len(pending_users - {target.username}) >= capacity:
        raise HTTPException(409, "O grupo atingiu a capacidade do plano.")
    for item in pending:
        if item.username == target.username:
            item.status = "revogado"
    matrix_action(login, "POST", room_path(room) + "/invite", {"user_id": recipient})
    code = secrets.token_urlsafe(32)
    db.add(GroupInvite(code_digest=digest(code), room=room, username=target.username,
                       created=now(), expires=now() + 86400, status="pendente"))
    db.commit()
    return {"code": code}


@router.post("/accept")
def accept(body: AcceptBody, account: Account = Depends(member), login: LoginSession = Depends(session),
           db: Session = Depends(database)):
    rate_limit(db, "group-accept:" + account.username, 8, 300)
    identifier = digest(body.invitation)
    invite = db.get(GroupInvite, identifier)
    if not invite or invite.username != account.username:
        raise HTTPException(404, "Convite indisponível.")
    db.get(Group, invite.room, with_for_update=True)
    invite = db.get(GroupInvite, identifier, with_for_update=True, populate_existing=True)
    if invite.status != "pendente" or invite.expires <= now():
        raise HTTPException(404, "Convite indisponível.")
    consume_otp(body.code, account, db)
    matrix_action(login, "POST", room_path(invite.room) + "/join", {})
    invite.status = "aceito"
    db.commit()
    return {"room": invite.room}


@router.delete("/{room}/invites/{identifier}")
def revoke(room: str, identifier: str, account: Account = Depends(member), db: Session = Depends(database)):
    require_owner(db, room, account)
    invite = db.get(GroupInvite, identifier, with_for_update=True)
    if not invite or invite.room != room or invite.status != "pendente":
        raise HTTPException(404, "Convite indisponível.")
    invite.status = "revogado"
    db.commit()
    return {"ok": True}


@router.delete("/{room}/members/{username}")
def remove(room: str, username: str, account: Account = Depends(member),
           login: LoginSession = Depends(session), db: Session = Depends(database)):
    require_owner(db, room, account)
    if username == account.username or db.get(Account, username) is None:
        raise HTTPException(422, "Participante inválido.")
    invites = list(db.scalars(select(GroupInvite).where(GroupInvite.room == room,
                  GroupInvite.username == username).with_for_update()))
    server = login.matrix_user.split(":", 1)[1] if login.matrix_user else ""
    matrix_action(login, "POST", room_path(room) + "/kick", {"user_id": f"@{username}:{server}"})
    for invite in invites:
        invite.status = "revogado"
    db.commit()
    return {"ok": True}


class Community(Base):
    __tablename__ = "main_community"
    id: Mapped[int] = mapped_column(primary_key=True)
    room: Mapped[str]


community_router = APIRouter(prefix="/api/community")


@community_router.post("")
def initialize_community(body: Code, account: Account = Depends(member),
                         login: LoginSession = Depends(session), db: Session = Depends(database)):
    from stripe_admin import Owner, confirm, is_owner
    if not is_owner(db, account):
        raise HTTPException(403, "Acesso reservado ao proprietário.")
    confirm(body, account, db)
    db.get(Owner, 1, with_for_update=True)
    existing = db.get(Community, 1)
    if existing:
        db.commit()
        return {"room": existing.room}
    result = matrix_action(login, "POST", "createRoom", {
        "visibility": "private", "preset": "public_chat", "name": "Comunidade Conecta BR",
        "creation_content": {"m.federate": False},
        "power_level_content_override": {"invite": 100},
        "initial_state": [ENCRYPTION, {"type": "m.room.history_visibility", "state_key": "",
                                        "content": {"history_visibility": "joined"}}],
    })
    db.add(Community(id=1, room=result["room_id"]))
    db.commit()
    return {"room": result["room_id"]}


@community_router.post("/join")
def join_community(account: Account = Depends(member), login: LoginSession = Depends(session),
                   db: Session = Depends(database)):
    record = db.get(Community, 1)
    if not record:
        raise HTTPException(404, "A comunidade ainda não foi aberta pelo proprietário.")
    matrix_action(login, "POST", room_path(record.room) + "/join", {})
    return {"room": record.room}
