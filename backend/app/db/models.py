from datetime import datetime
from uuid import uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def uid() -> str:
    return str(uuid4())


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)


class Wallet(Base):
    __tablename__ = "wallets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    balance_paise: Mapped[int] = mapped_column(Integer, default=0)
    reserved_paise: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Merchant(Base):
    __tablename__ = "merchants"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    trust_score: Mapped[int] = mapped_column(Integer, default=80)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(80), index=True)
    price_paise: Mapped[int] = mapped_column(Integer)
    discount_paise: Mapped[int] = mapped_column(Integer, default=0)
    tax_bps: Mapped[int] = mapped_column(Integer, default=1800)
    shipping_paise: Mapped[int] = mapped_column(Integer, default=0)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    rating_milli: Mapped[int] = mapped_column(Integer, default=4000)
    quality_score: Mapped[int] = mapped_column(Integer, default=75)


class AuthorizationPolicy(Base):
    __tablename__ = "authorization_policies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    max_per_transaction_paise: Mapped[int] = mapped_column(Integer, default=500000)
    max_per_day_paise: Mapped[int] = mapped_column(Integer, default=1000000)
    max_per_session_paise: Mapped[int] = mapped_column(Integer, default=600000)
    max_price_change_percent: Mapped[int] = mapped_column(Integer, default=5)
    require_confirmation_above_paise: Mapped[int] = mapped_column(Integer, default=300000)
    allowed_merchants: Mapped[list] = mapped_column(JSON, default=list)
    allowed_categories: Mapped[list] = mapped_column(JSON, default=list)
    max_quantity: Mapped[int] = mapped_column(Integer, default=5)


class PurchaseProposal(Base):
    __tablename__ = "purchase_proposals"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    session_id: Mapped[str] = mapped_column(String(80), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    reason_codes: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Authorization(Base):
    __tablename__ = "authorizations"
    authorization_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    proposal_id: Mapped[str] = mapped_column(ForeignKey("purchase_proposals.id"), unique=True)
    session_id: Mapped[str] = mapped_column(String(80), index=True)
    product_id: Mapped[str] = mapped_column(String(40))
    merchant_id: Mapped[str] = mapped_column(String(36))
    amount_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    policy_version: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(20), default="AUTHORIZED")
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class FundReservation(Base):
    __tablename__ = "fund_reservations"
    reservation_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    wallet_id: Mapped[str] = mapped_column(ForeignKey("wallets.id"), index=True)
    authorization_id: Mapped[str] = mapped_column(ForeignKey("authorizations.authorization_id"), unique=True)
    amount_paise: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(20), default="RESERVED")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    authorization_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    reservation_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    trace_id: Mapped[str] = mapped_column(String(36), index=True)
    amount_paise: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(24), default="CREATED")
    gateway_payment_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    trace_id: Mapped[str] = mapped_column(String(36), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    previous_hash: Mapped[str] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("trace_id", "sequence", name="uq_audit_trace_sequence"),)
