"""Run inside the application container to bootstrap a verified owner."""
from argparse import ArgumentParser

from sqlalchemy.orm import Session

from app import Account, Base, engine, vault
from stripe_admin import Owner

parser = ArgumentParser()
parser.add_argument("username")
options = parser.parse_args()
vault()
Base.metadata.create_all(engine)
with Session(engine) as db:
    account = db.get(Account, options.username)
    if not account or not account.otp_ready:
        raise SystemExit("Crie a conta e confirme o TOTP primeiro.")
    existing = db.get(Owner, 1)
    if existing and existing.username != options.username:
        raise SystemExit("O proprietário já está definido.")
    if not existing:
        db.add(Owner(id=1, username=account.username))
        db.commit()
    print(f"Proprietário confirmado: @{account.username}")
