"""
SQLAlchemy ORM Models.

Defines the database schema for the Customer Segmentation Platform.
Normalized into four tables: Customers, Products, Orders, OrderItems.

Schema:
    customers     - One row per unique customer
    products      - One row per unique product (stock code)
    orders        - One row per invoice
    order_items   - One row per line item in an invoice
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Customer(Base):
    """
    Customer dimension table.

    Stores unique customer identifiers and their associated country.
    One customer can have many orders.
    """

    __tablename__ = "customers"

    customer_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=False,
        comment="Unique customer identifier",
    )
    country: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Customer's country",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    orders: Mapped[list["Order"]] = relationship(
        back_populates="customer",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Customer(customer_id={self.customer_id}, country='{self.country}')>"


class Product(Base):
    """
    Product dimension table.

    Stores unique stock codes and their descriptions.
    One product can appear in many order items.
    """

    __tablename__ = "products"

    stock_code: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
        comment="Unique product stock code",
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Product description",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    order_items: Mapped[list["OrderItem"]] = relationship(
        back_populates="product",
    )

    def __repr__(self) -> str:
        return f"<Product(stock_code='{self.stock_code}', description='{self.description[:30]}...')>"


class Order(Base):
    """
    Order (invoice) fact table.

    Represents a single invoice/transaction. Each order belongs to
    one customer and contains many order items.
    """

    __tablename__ = "orders"
    __table_args__ = (
        Index("ix_orders_customer_id", "customer_id"),
        Index("ix_orders_invoice_date", "invoice_date"),
    )

    invoice: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
        comment="Invoice number (unique per transaction)",
    )
    customer_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.customer_id", ondelete="CASCADE"),
        nullable=False,
        comment="Foreign key to customers table",
    )
    invoice_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Date and time of the invoice",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    customer: Mapped["Customer"] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Order(invoice='{self.invoice}', customer_id={self.customer_id})>"


class OrderItem(Base):
    """
    Order item line table.

    Represents a single line item within an invoice. Each item
    references one product and one order.
    """

    __tablename__ = "order_items"
    __table_args__ = (
        Index("ix_order_items_invoice", "invoice"),
        Index("ix_order_items_stock_code", "stock_code"),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        comment="Auto-generated primary key",
    )
    invoice: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("orders.invoice", ondelete="CASCADE"),
        nullable=False,
        comment="Foreign key to orders table",
    )
    stock_code: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("products.stock_code", ondelete="CASCADE"),
        nullable=False,
        comment="Foreign key to products table",
    )
    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Number of units ordered",
    )
    price: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Unit price",
    )
    line_total: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Quantity * Price",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    order: Mapped["Order"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship(back_populates="order_items")

    def __repr__(self) -> str:
        return (
            f"<OrderItem(id={self.id}, invoice='{self.invoice}', "
            f"stock_code='{self.stock_code}', qty={self.quantity})>"
        )
