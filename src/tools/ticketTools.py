from langchain.tools import tool
from src.database.db import SessionLocal
from src.models.ticketModel import CreateTicket, TicketCategory
from src.schemas.ticketSchema import SupportTicket


@tool(args_schema=CreateTicket)
def create_ticket(description: str, category: TicketCategory) -> str:
    """Create a new support ticket in the database.

    Use this tool ONLY when the user explicitly asks to raise, create, open,
    or submit a support ticket/request.

    Args:
        description: Detailed description of the support issue (minimum 10 characters).
        category: Ticket category (hardware, software, network, access, or other).
    """
    db = SessionLocal()
    try:
        ticket = SupportTicket(
            description=description,
            category=category.value if isinstance(category, TicketCategory) else str(category),
        )
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
        return (
            f"Support ticket created successfully. "
            f"Ticket ID: {ticket.id}, Category: {ticket.category}, Description: {ticket.description}"
        )
    finally:
        db.close()
