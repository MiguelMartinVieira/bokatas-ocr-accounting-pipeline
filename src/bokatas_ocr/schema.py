"""What the model must return. The descriptions are part of the prompt."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Category(StrEnum):
    """The NGO's official budget lines, so the values stay in Spanish."""

    BREAD = "Panadería"
    COLD_CUTS = "Embutidos"
    CHEESE = "Quesos"
    DRINKS = "Bebidas"
    OMELETTES = "Tortillas"
    PRODUCE = "Frutas y Verduras"
    SUPPLIES = "Desechables y Enseres"
    TRANSPORT = "Logística y Transporte"
    OTHER = "Otros"


class Line(BaseModel):
    category: Category
    description: str = Field(description="Product as printed on the receipt")
    quantity: float | None = None
    unit_price: float | None = Field(None, description="EUR")
    amount: float = Field(description="Total of this line in EUR")


class Receipt(BaseModel):
    date: str = Field(description="YYYY-MM-DD")
    vendor: str = Field(description="Trade name without legal suffix, e.g. Mercadona")
    number: str | None = Field(None, description="Receipt or invoice number as printed")
    total: float = Field(description="Amount paid in EUR, VAT included")
    lines: list[Line] = Field(default_factory=list)
