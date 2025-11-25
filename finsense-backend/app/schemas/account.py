from pydantic import BaseModel, EmailStr


class AccountCreate(BaseModel):
    username: str
    email: EmailStr
    password: str


class AccountLogin(BaseModel):
    email: EmailStr
    password: str
