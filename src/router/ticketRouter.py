from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.database.db import get_db
from src.models.ticketModel import CreateTicket, OutTicket,TicketList
from src.schemas.ticketSchema import SupportTicket 


ticket_router = APIRouter()


@ticket_router.get("/tickets", response_model=TicketList)
def get_all_tickets(db: Session = Depends(get_db)):
    tickets = (
        db.query(SupportTicket)
        .order_by(SupportTicket.id)
        .all()
    )

    return {"tickets":tickets}


@ticket_router.post(
    "/tickets",
    response_model=OutTicket,
    status_code=status.HTTP_201_CREATED
)
def create_ticket(
    ticket_data: CreateTicket,
    db: Session = Depends(get_db)
):
    ticket = SupportTicket(
        description=ticket_data.description,
        category=ticket_data.category.value
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return ticket


@ticket_router.delete("/tickets/{ticket_id}")
def delete_ticket(
    ticket_id: int,
    db: Session = Depends(get_db)
):
    ticket = (
        db.query(SupportTicket)
        .filter(SupportTicket.id == ticket_id)
        .first()
    )

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found"
        )

    db.delete(ticket)
    db.commit()

    return {"message": "Ticket deleted successfully"}