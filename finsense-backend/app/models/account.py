from app.db.base import Base
from sqlalchemy import Column, Integer, String


class Account(Base):
    __tablename__ = "account"
    id = Column(
        Integer, primary_key=True, index=True, nullable=False, autoincrement=True
    )
    username = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
