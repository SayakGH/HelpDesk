import os
import socket

from fastapi import FastAPI
from src.database.db import Base, engine
from src.router.authRouter import auth_router
from src.router.chatRouter import router as chat_router
from src.router.ticketRouter import ticket_router
from src.schemas import authSchema, memorySchema, ticketSchema  # noqa: F401

if os.getenv("FORCE_IPV4", "1") != "0":
    _orig_getaddrinfo = socket.getaddrinfo

    def _ipv4_preferred_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        results = _orig_getaddrinfo(host, port, family, type, proto, flags)
        ipv4 = [r for r in results if r[0] == socket.AF_INET]
        return ipv4 if ipv4 else results

    socket.getaddrinfo = _ipv4_preferred_getaddrinfo

app = FastAPI(    
    title="Help Desk App"
    )

Base.metadata.create_all(bind=engine)

@app.get("/")
def root():
    return{"message":"server is running use /api"}

app.include_router(auth_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(ticket_router, prefix="/api")
