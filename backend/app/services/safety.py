"""The only module permitted to invoke a PaymentGateway."""
from datetime import datetime, timedelta
import hashlib, json
from uuid import uuid4
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from app.core.errors import (AuthorizationRequired, BudgetExceeded, DailyLimitExceeded, DuplicateInProgress, InsufficientFunds, PriceChanged, QuantityLimitExceeded, SessionLimitExceeded, StockUnavailable, SuspiciousTransaction, UnauthorizedCategory, UnauthorizedMerchant)
from app.db.models import AuditEvent, Authorization, AuthorizationPolicy, FundReservation, Merchant, Product, PurchaseProposal, Transaction, User, Wallet
from app.schemas import PriceBreakdown, TransactionResponse

GENESIS = "0" * 64
def price(p: Product, qty: int) -> PriceBreakdown:
    subtotal = p.price_paise * qty; discount = p.discount_paise * qty; tax = (subtotal - discount) * p.tax_bps // 10000
    return PriceBreakdown(subtotal_paise=subtotal, discount_paise=discount, tax_paise=tax, shipping_paise=p.shipping_paise, total_paise=subtotal-discount+tax+p.shipping_paise)
def audit(db: Session, trace: str, event_type: str, payload: dict) -> None:
    # Explicit allow-list: payloads are controlled by backend, never raw request/secrets.
    previous = db.scalars(select(AuditEvent).where(AuditEvent.trace_id == trace).order_by(AuditEvent.sequence.desc())).first()
    sequence, previous_hash = (previous.sequence + 1, previous.event_hash) if previous else (1, GENESIS)
    canonical = json.dumps({"sequence": sequence, "event_type": event_type, "payload": payload}, sort_keys=True, separators=(",", ":"))
    db.add(AuditEvent(trace_id=trace, sequence=sequence, event_type=event_type, payload=payload, previous_hash=previous_hash, event_hash=hashlib.sha256((canonical+previous_hash).encode()).hexdigest()))
def verify_chain(db: Session, trace: str) -> str:
    previous = GENESIS
    events = db.scalars(select(AuditEvent).where(AuditEvent.trace_id == trace).order_by(AuditEvent.sequence)).all()
    for expected, item in enumerate(events, 1):
        canonical = json.dumps({"sequence": item.sequence, "event_type": item.event_type, "payload": item.payload}, sort_keys=True, separators=(",", ":"))
        if item.sequence != expected or item.previous_hash != previous or item.event_hash != hashlib.sha256((canonical+previous).encode()).hexdigest(): return "TAMPER_DETECTED"
        previous = item.event_hash
    return "VALID"
def policy_check(db: Session, user_id: str, proposal: PurchaseProposal, product: Product, breakdown: PriceBreakdown, policy: AuthorizationPolicy) -> None:
    if breakdown.total_paise > policy.max_per_transaction_paise: raise BudgetExceeded()
    if proposal.quantity > policy.max_quantity: raise QuantityLimitExceeded()
    if policy.allowed_merchants and product.merchant_id not in policy.allowed_merchants: raise UnauthorizedMerchant()
    if policy.allowed_categories and product.category not in policy.allowed_categories: raise UnauthorizedCategory()
    completed = db.scalar(select(func.coalesce(func.sum(Transaction.amount_paise), 0)).where(Transaction.user_id == user_id, Transaction.state == "COMMITTED")) or 0
    if completed + breakdown.total_paise > policy.max_per_day_paise: raise DailyLimitExceeded()
    session_spend = db.scalar(select(func.coalesce(func.sum(Transaction.amount_paise), 0)).join(Authorization, Transaction.authorization_id == Authorization.authorization_id).where(Authorization.session_id == proposal.session_id, Transaction.state == "COMMITTED")) or 0
    if session_spend + breakdown.total_paise > policy.max_per_session_paise: raise SessionLimitExceeded()
def risk(breakdown: PriceBreakdown, policy: AuthorizationPolicy, quantity: int) -> tuple[int, str, list[str]]:
    score = 0; factors=[]
    utilization = breakdown.total_paise * 100 // policy.max_per_transaction_paise
    if utilization >= 90: score += 50; factors.append("HIGH_BUDGET_UTILIZATION")
    if quantity >= 4: score += 30; factors.append("UNUSUAL_QUANTITY")
    if breakdown.total_paise >= policy.require_confirmation_above_paise: score += 20; factors.append("HIGH_VALUE")
    level = "HIGH" if score > 70 else "MEDIUM" if score > 30 else "LOW"
    return score, level, factors
def create_authorization(db: Session, user_id: str, proposal_id: str, trace: str) -> Authorization:
    proposal = db.get(PurchaseProposal, proposal_id)
    if not proposal or proposal.user_id != user_id: raise AuthorizationRequired()
    product = db.get(Product, proposal.product_id); policy = db.scalar(select(AuthorizationPolicy).where(AuthorizationPolicy.user_id == user_id))
    if not product or not policy: raise AuthorizationRequired()
    breakdown = price(product, proposal.quantity); audit(db, trace, "PRICE_CALCULATED", {"proposal_id": proposal.id, "total_paise": breakdown.total_paise})
    policy_check(db, user_id, proposal, product, breakdown, policy); audit(db, trace, "POLICY_CHECK", {"decision":"ALLOW"})
    score, level, factors = risk(breakdown, policy, proposal.quantity); audit(db, trace, "RISK_ASSESSED", {"score":score,"risk_level":level,"factors":factors})
    if level == "HIGH": raise SuspiciousTransaction()
    auth = Authorization(user_id=user_id, proposal_id=proposal.id, session_id=proposal.session_id, product_id=product.id, merchant_id=product.merchant_id, amount_paise=breakdown.total_paise, policy_version=policy.version, expires_at=datetime.utcnow()+timedelta(minutes=10))
    db.add(auth); db.flush(); audit(db, trace, "AUTHORIZATION_CHECK", {"authorization_id":auth.authorization_id,"decision":"AUTHORIZED"}); return auth
def reserve(db: Session, authorization: Authorization, trace: str) -> FundReservation:
    if authorization.state != "AUTHORIZED" or authorization.expires_at < datetime.utcnow(): raise AuthorizationRequired()
    wallet = db.scalar(select(Wallet).where(Wallet.user_id == authorization.user_id))
    # optimistic atomic debit reservation; row count prevents overspend even under concurrent requests.
    result = db.execute(update(Wallet).where(Wallet.id == wallet.id, Wallet.balance_paise-Wallet.reserved_paise >= authorization.amount_paise, Wallet.version == wallet.version).values(reserved_paise=Wallet.reserved_paise+authorization.amount_paise, version=Wallet.version+1))
    if result.rowcount != 1: raise InsufficientFunds()
    reservation = FundReservation(wallet_id=wallet.id, authorization_id=authorization.authorization_id, amount_paise=authorization.amount_paise)
    db.add(reservation); authorization.state="RESERVED"; db.flush(); audit(db, trace, "FUNDS_RESERVED", {"reservation_id":reservation.reservation_id,"amount_paise":reservation.amount_paise}); return reservation
def release(db: Session, reservation: FundReservation, trace: str) -> None:
    if reservation.state != "RESERVED": return
    wallet=db.get(Wallet,reservation.wallet_id); wallet.reserved_paise -= reservation.amount_paise; wallet.version += 1; reservation.state="RELEASED"; audit(db,trace,"RESERVATION_RELEASED",{"reservation_id":reservation.reservation_id})
def commit(db: Session, reservation: FundReservation, trace: str) -> None:
    wallet=db.get(Wallet,reservation.wallet_id)
    if reservation.state != "RESERVED" or wallet.balance_paise < reservation.amount_paise: raise InsufficientFunds()
    wallet.reserved_paise -= reservation.amount_paise; wallet.balance_paise -= reservation.amount_paise; wallet.version += 1; reservation.state="COMMITTED"; audit(db,trace,"FUNDS_COMMITTED",{"reservation_id":reservation.reservation_id})
def execute_purchase(db: Session, user_id: str, authorization_id: str, idempotency_key: str, gateway) -> TransactionResponse:
    trace=str(uuid4()); audit(db,trace,"SCHEMA_VALIDATED",{"decision":"ALLOW"})
    existing=db.scalar(select(Transaction).where(Transaction.idempotency_key==idempotency_key))
    if existing:
        if existing.state == "COMMITTED": return TransactionResponse(transaction_id=existing.id,trace_id=existing.trace_id,state=existing.state,amount_paise=existing.amount_paise,gateway_payment_id=existing.gateway_payment_id,idempotent_replay=True)
        raise DuplicateInProgress()
    auth=db.get(Authorization,authorization_id)
    if not auth or auth.user_id != user_id: raise AuthorizationRequired()
    reservation=reserve(db,auth,trace)
    proposal=db.get(PurchaseProposal,auth.proposal_id); product=db.get(Product,auth.product_id); policy=db.scalar(select(AuthorizationPolicy).where(AuthorizationPolicy.user_id==user_id))
    if not product or product.stock < proposal.quantity: release(db,reservation,trace); raise StockUnavailable()
    fresh=price(product,proposal.quantity); drift=abs(fresh.total_paise-auth.amount_paise)*100/(auth.amount_paise or 1)
    if fresh.total_paise != auth.amount_paise or drift > policy.max_price_change_percent: release(db,reservation,trace); raise PriceChanged()
    tx=Transaction(user_id=user_id,authorization_id=auth.authorization_id,reservation_id=reservation.reservation_id,idempotency_key=idempotency_key,trace_id=trace,amount_paise=fresh.total_paise,state="EXECUTING"); db.add(tx); db.flush(); audit(db,trace,"PRECHECKOUT_VALIDATION",{"decision":"ALLOW"})
    try:
        audit(db,trace,"RAZORPAY_REQUEST",{"mode":gateway.mode}); receipt=gateway.create_payment(fresh.total_paise,idempotency_key); tx.gateway_payment_id=receipt["payment_id"]
        if not gateway.verify_payment(receipt["payment_id"]): raise RuntimeError("verification failed")
        commit(db,reservation,trace); tx.state="COMMITTED"; auth.state="COMPLETED"; tx.result_json={"payment_id":tx.gateway_payment_id}; audit(db,trace,"PAYMENT_VERIFIED",{"decision":"SUCCESS"})
    except Exception:
        release(db,reservation,trace); tx.state="ROLLED_BACK"; auth.state="ROLLED_BACK"; audit(db,trace,"PAYMENT_FAILED",{"decision":"ROLLBACK"}); raise
    return TransactionResponse(transaction_id=tx.id,trace_id=trace,state=tx.state,amount_paise=tx.amount_paise,gateway_payment_id=tx.gateway_payment_id)
