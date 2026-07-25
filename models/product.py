from sqlmodel import SQLModel, Field, Relationship
from datetime import datetime
from typing import Optional, List
from pydantic import field_validator
import re



class Supplier(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    name: str = Field(index=True, unique=True)

    contact_person: str

    email: str = Field(index=True, unique=True)

    phone: str

    is_active: bool = True

    products: List["Product"] = Relationship(back_populates="supplier")


class Product(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    name: str = Field(index=True)
    description: str

    brand: str = Field(index=True)

    category: str = Field(index=True)

    price: float = Field(gt=0)

    stock: int = Field(ge=0)

    warranty_months: int = Field(ge=0)

    sku: str = Field(index=True, unique=True)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    supplier_id: Optional[int] = Field(
        default=None,
        foreign_key="supplier.id"
    )

    supplier: Optional["Supplier"] = Relationship(
        back_populates="products"
    )

class ProductCreate(SQLModel):
    name: str
    description: str = Field(min_length=10, max_length=500)
    brand: str
    category: str
    price: float = Field(gt=0)
    stock: int = Field(ge=0)
    warranty_months: int = Field(ge=0)
    sku: str
    supplier_id: Optional[int] = None

    # -----------------------------
    # Name Validation
    # -----------------------------
    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Product name cannot be empty")

        if not value[0].isupper():
            raise ValueError("Name must start with a capital letter")

        if re.search(r"[^a-zA-Z0-9\s\-]", value):
            raise ValueError(
                "Name cannot contain special characters except hyphens"
            )

        return value

    # -----------------------------
    # Brand Validation
    # -----------------------------
    @field_validator("brand")
    @classmethod
    def validate_brand(cls, value):

        allowed_brands = {
            "HP": "HP",
            "DELL": "Dell",
            "LENOVO": "Lenovo",
            "APPLE": "Apple",
            "SAMSUNG": "Samsung",
            "INTEL": "Intel",
            "AMD": "AMD",
            "CORSAIR": "Corsair",
            "LOGITECH": "Logitech",
            "OTHER": "Other"
        }

        brand = value.strip().upper()

        if brand not in allowed_brands:
            raise ValueError(
                f"Brand must be one of: {', '.join(allowed_brands.values())}"
            )

        return allowed_brands[brand]

    # -----------------------------
    # Category Validation
    # -----------------------------
    @field_validator("category")
    @classmethod
    def validate_category(cls, value):

        allowed_categories = [
            "Laptops",
            "Monitors",
            "Storage",
            "Processors",
            "Memory",
            "Keyboards",
            "Mice",
            "Accessories"
        ]

        value = value.strip().lower()

        for category in allowed_categories:
            if category.lower() == value:
                return category

        raise ValueError(
            f"Category must be one of: {', '.join(allowed_categories)}"
        )

    # -----------------------------
    # Price Validation
    # -----------------------------
    @field_validator("price")
    @classmethod
    def validate_price(cls, value):

        if round(value, 2) != value:
            raise ValueError("Price can have at most 2 decimal places")

        if value < 100:
            raise ValueError("Minimum price is 100 KSh")

        if value > 500000:
            raise ValueError("Maximum price is 500000 KSh")

        return round(value, 2)

    # -----------------------------
    # SKU Validation
    # -----------------------------
    @field_validator("sku")
    @classmethod
    def validate_sku(cls, value):

        pattern = r"^[A-Z]{3,4}-[A-Z]{2,4}-[0-9]{4}$"

        if not re.match(pattern, value):
            raise ValueError(
                "SKU must follow the format CAT-BRAND-XXXX (e.g. LAP-DEL-0001)"
            )

        valid_categories = [
            "LAP",
            "MON",
            "STO",
            "PRO",
            "MEM",
            "KEY",
            "MOU",
            "ACC"
        ]

        category_code = value.split("-")[0]

        if category_code not in valid_categories:
            raise ValueError("Invalid category code in SKU")

        return value

    # -----------------------------
    # Warranty Validation
    # -----------------------------
    @field_validator("warranty_months")
    @classmethod
    def validate_warranty(cls, value, info):

        if value < 0 or value > 36:
            raise ValueError("Warranty must be between 0 and 36 months")

        price = info.data.get("price")

        if price is not None and price > 50000 and value < 12:
            raise ValueError(
                "Products costing more than 50,000 KSh must have at least 12 months warranty"
            )

        return value


class SupplierCreate(SQLModel):
    name: str
    contact_person: str
    email: str
    phone: str
    is_active: bool = True

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):

        pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"

        if not re.match(pattern, value):
            raise ValueError("Invalid email address")

        return value.lower()

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value):

        pattern = r"^(?:\+254|0)[17]\d{8}$"

        if not re.match(pattern, value):
            raise ValueError(
                "Phone number must be a valid Kenyan number"
            )

        return value
    
class SupplierUpdate(SQLModel):
    name: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None


class ProductUpdate(SQLModel):
    name: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    category: Optional[str] = None
    price: Optional[float] = Field(default=None, gt=0)
    stock: Optional[int] = Field(default=None, ge=0)
    warranty_months: Optional[int] = Field(default=None, ge=0)
    sku: Optional[str] = None
    supplier_id: Optional[int] = None

class BulkUpdateRequest(SQLModel):
    category: str
    discount_percentage: float = Field(gt=0, le=100)

    @field_validator("category")
    @classmethod
    def validate_category(cls, value):

        allowed_categories = [
            "Laptops",
            "Monitors",
            "Storage",
            "Processors",
            "Memory",
            "Keyboards",
            "Mice",
            "Accessories"
        ]

        value = value.strip().lower()

        for category in allowed_categories:
            if category.lower() == value:
                return category

        raise ValueError(
            f"Category must be one of: {', '.join(allowed_categories)}"
        )
class StockAdjustment(SQLModel):
    product_id: int
    quantity_to_add: int = Field(gt=0)