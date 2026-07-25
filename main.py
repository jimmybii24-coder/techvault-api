from fastapi import FastAPI, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from sqlmodel import Session, select
from sqlalchemy.exc import IntegrityError

from datetime import datetime
from typing import List
import logging

from models.product import (
    Product,
    ProductCreate,
    ProductUpdate,
    BulkUpdateRequest,
    StockAdjustment
)

from database.session import create_db_and_tables, get_session
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="TechVault Inventory API",
    version="1.0.0"
)
logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)

@app.on_event("startup")
def on_startup():
    create_db_and_tables()
# ============================================================
# GLOBAL EXCEPTION HANDLERS
# ============================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):

    logger.warning(f"HTTP Exception: {exc.detail}")

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "status_code": exc.status_code,
            "message": exc.detail,
            "timestamp": datetime.utcnow().isoformat(),
            "path": request.url.path
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):

    errors = []

    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "status_code": 422,
            "message": "Validation error",
            "errors": errors,
            "timestamp": datetime.utcnow().isoformat(),
            "path": request.url.path
        }
    )


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):

    logger.error(f"Integrity Error: {exc}")

    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "success": False,
            "status_code": 409,
            "message": "Duplicate entry or database constraint violation.",
            "timestamp": datetime.utcnow().isoformat(),
            "path": request.url.path
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):

    logger.exception(f"Unhandled Exception: {exc}")

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
         "success": False,
           "status_code": 500,
           "message": "An internal server error occurred.",
           "timestamp": datetime.utcnow().isoformat(),
           "path": request.url.path
       }
    )



@app.post("/products", response_model=Product, status_code=201)
def create_product(
    product: ProductCreate,
    session: Session = Depends(get_session)
):
    db_product = Product(**product.model_dump())

    session.add(db_product)
    session.commit()
    session.refresh(db_product)

    return db_product



@app.get("/products")
def get_products(
    brand: str | None = None,
    category: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    skip: int = 0,
    limit: int = 10,
    session: Session = Depends(get_session)
):
    statement = select(Product)

    if brand:
        statement = statement.where(Product.brand == brand)

    if category:
        statement = statement.where(Product.category == category)

    if min_price is not None:
        statement = statement.where(Product.price >= min_price)

    if max_price is not None:
        statement = statement.where(Product.price <= max_price)

    statement = statement.offset(skip).limit(limit)

    return session.exec(statement).all()


@app.get("/products/search")
def search_products(
    name: str,
    session: Session = Depends(get_session)
):
    statement = select(Product).where(
        Product.name.contains(name)
    )

    products = session.exec(statement).all()

    if not products:
        raise HTTPException(
            status_code=404,
            detail="No matching products found"
        )

    return products



@app.patch("/products/bulk-update")
def bulk_update_products(
    update: BulkUpdateRequest,
    session: Session = Depends(get_session)
):
    products = session.exec(
        select(Product).where(
            Product.category == update.category
        )
    ).all()

    if not products:
        raise HTTPException(
            status_code=404,
            detail=f"No products found in category '{update.category}'"
        )

    updated_products = []

    for product in products:

        discount = product.price * (update.discount_percentage / 100)
        new_price = round(product.price - discount, 2)

        # Assignment Requirement:
        # Price must never go below 100 KSh
        if new_price < 100:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Discount would reduce '{product.name}' "
                    "below the minimum price of 100 KSh."
                )
            )

        product.price = new_price
        product.updated_at = datetime.utcnow()

        session.add(product)

        updated_products.append({
            "id": product.id,
            "name": product.name,
            "new_price": product.price
        })

    session.commit()

    logger.info(
        f"Bulk update: {len(updated_products)} "
        f"products in category '{update.category}' "
        f"discounted by {update.discount_percentage}%."
    )

    return {
        "message": f"{len(updated_products)} products updated successfully.",
        "discount_applied": f"{update.discount_percentage}%",
        "updated_products": updated_products
    }

@app.patch("/products/adjust-stock")
def adjust_stock(
    adjustments: List[StockAdjustment],
    session: Session = Depends(get_session)
):
    successful_updates = []
    failed_updates = []

    for adjustment in adjustments:
        product = session.get(Product, adjustment.product_id)

        # Check if product exists
        if not product:
            failed_updates.append({
                "product_id": adjustment.product_id,
                "reason": "Product not found"
            })
            continue

        new_stock = product.stock + adjustment.quantity_to_add

        # Check maximum stock
        if new_stock > 5000:
            failed_updates.append({
                "product_id": adjustment.product_id,
                "reason": "Stock cannot exceed 5000 units"
            })
            continue

        product.stock = new_stock
        session.add(product)

        successful_updates.append({
            "product_id": product.id,
            "product_name": product.name,
            "new_stock": product.stock
        })

    session.commit()

    return {
        "message": "Stock adjustment completed.",
        "successful_updates": successful_updates,
        "failed_updates": failed_updates
    }





@app.patch("/products/{product_id}")
def update_product(
    product_id: int,
    update: ProductUpdate,
    session: Session = Depends(get_session)
):
    product = session.get(Product, product_id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    product_data = update.model_dump(exclude_unset=True)

    for key, value in product_data.items():
        setattr(product, key, value)

    product.updated_at = datetime.utcnow()

    session.add(product)
    session.commit()
    session.refresh(product)

    return product


@app.get("/products/{product_id}", response_model=Product)
def get_product(
    product_id: int,
    session: Session = Depends(get_session)
):
    product = session.get(Product, product_id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product


# ==========================
# DELETE PRODUCT
# ==========================

@app.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    session: Session = Depends(get_session)
):
    product = session.get(Product, product_id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    session.delete(product)
    session.commit()

    return {"message": "Product deleted successfully"}