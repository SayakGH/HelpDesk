from pydantic import BaseModel, ConfigDict,Field
from enum import Enum

class TicketCategory(str, Enum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    NETWORK = "network"
    ACCESS = "access"
    OTHER= "other"

class CreateTicket(BaseModel):
    description:str=Field(
        min_length=10,
        description="descriotipn about the support ticket"
        )
    category:TicketCategory

class OutTicket(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    description:str
    category:TicketCategory

class TicketList(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    tickets:list[OutTicket]