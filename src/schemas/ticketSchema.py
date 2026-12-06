from src.database.db import Base
from sqlalchemy import Column,Integer,String


class SupportTicket(Base):
    __tablename__="supportticket"

    id=Column(Integer,primary_key=True,autoincrement=True,index=True)
    description=Column(String,nullable=False)
    category=Column(String,nullable=False)