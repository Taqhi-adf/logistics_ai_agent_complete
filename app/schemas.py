from datetime import datetime, timezone
from pydantic import BaseModel, Field, field_validator


class ShipmentPayload(BaseModel):
    shipment_id: str = Field(min_length=2, max_length=100)
    temperature: float = Field(ge=-100, le=100)
    location: str = Field(min_length=2, max_length=200)
    product_type: str = Field(default="vaccine", min_length=2, max_length=80)
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("shipment_id", "location", "product_type")
    @classmethod
    def trim_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value cannot be blank")
        return cleaned

    @field_validator("observed_at")
    @classmethod
    def ensure_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class ShipmentResponse(BaseModel):
    status: str
    event_id: int
    shipment_id: str
    decision: str
    recommendation: str
    retrieved_context: list[str]
    duplicate: bool = False
