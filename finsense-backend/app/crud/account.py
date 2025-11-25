from app.core.security import get_password_hash, verify_password
from app.models.account import Account
from app.schemas.account import AccountCreate
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select


async def create_account(db: AsyncSession, account: AccountCreate) -> Account:
    res = await db.execute(select(Account).where(Account.email == account.email))
    existing_account = res.scalar_one_or_none()
    if existing_account:
        raise HTTPException(status_code=400, detail="Email already exists")

    try:
        db_account = Account(
            username=account.username,
            email=account.email,
            password=get_password_hash(account.password),
        )
        db.add(db_account)
        await db.commit()
        await db.refresh(db_account)
        return db_account
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Database error")


async def authenticate_account(db: AsyncSession, email: str, password: str) -> Account:
    result = await db.execute(select(Account).where(Account.email == email))
    db_account = result.scalar_one_or_none()
    if not db_account or not verify_password(password, db_account.password):
        return None
    return db_account
