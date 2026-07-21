"""initial schema

Revision ID: c5a48f539871
Revises:
Create Date: 2026-07-19 14:24:17.121642+00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c5a48f539871"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Customers table
    op.create_table(
        "customers",
        sa.Column("customer_id", sa.BigInteger(), autoincrement=False, nullable=False,
                  comment="Unique customer identifier"),
        sa.Column("country", sa.String(length=100), nullable=False,
                  comment="Customer's country"),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("customer_id"),
    )

    # Products table
    op.create_table(
        "products",
        sa.Column("stock_code", sa.String(length=50), nullable=False,
                  comment="Unique product stock code"),
        sa.Column("description", sa.Text(), nullable=False,
                  comment="Product description"),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("stock_code"),
    )

    # Orders table
    op.create_table(
        "orders",
        sa.Column("invoice", sa.String(length=50), nullable=False,
                  comment="Invoice number (unique per transaction)"),
        sa.Column("customer_id", sa.BigInteger(), nullable=False,
                  comment="Foreign key to customers table"),
        sa.Column("invoice_date", sa.DateTime(timezone=True), nullable=False,
                  comment="Date and time of the invoice"),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("invoice"),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.customer_id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"])
    op.create_index("ix_orders_invoice_date", "orders", ["invoice_date"])

    # OrderItems table
    op.create_table(
        "order_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False,
                  comment="Auto-generated primary key"),
        sa.Column("invoice", sa.String(length=50), nullable=False,
                  comment="Foreign key to orders table"),
        sa.Column("stock_code", sa.String(length=50), nullable=False,
                  comment="Foreign key to products table"),
        sa.Column("quantity", sa.Integer(), nullable=False,
                  comment="Number of units ordered"),
        sa.Column("price", sa.Float(), nullable=False,
                  comment="Unit price"),
        sa.Column("line_total", sa.Float(), nullable=False,
                  comment="Quantity * Price"),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["invoice"], ["orders.invoice"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["stock_code"], ["products.stock_code"],
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_order_items_invoice", "order_items", ["invoice"])
    op.create_index("ix_order_items_stock_code", "order_items", ["stock_code"])


def downgrade() -> None:
    op.drop_table("order_items")
    op.drop_table("orders")
    op.drop_table("products")
    op.drop_table("customers")
