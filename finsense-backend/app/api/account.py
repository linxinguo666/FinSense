from app.core.security import create_access_token
from app.crud.account import authenticate_account, create_account
from app.db.session import get_db
from app.schemas.account import AccountCreate, AccountLogin
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api/account", tags=["account"])


@router.post("/register")
async def register(account: AccountCreate, db: AsyncSession = Depends(get_db)):
    return await create_account(db, account)


@router.post("/login")
async def login(account: AccountLogin, db: AsyncSession = Depends(get_db)):
    db_account = await authenticate_account(db, account.email, account.password)
    if not db_account:
        raise HTTPException(status_code=401, detail="Unauthorized")
    token = create_access_token(data={"sub": db_account.id})
    return {
        "message": "Login successful",
        "account_id": db_account.id,
        "access_token": token,
        "token_type": "bearer",
    }
