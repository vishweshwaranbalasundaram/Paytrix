"""Deterministic local data used only in the MOCK/demo environment."""
from sqlalchemy import select

from app.db.models import AuthorizationPolicy, Merchant, Product, User, Wallet


def seed_demo_data(db) -> None:
    if db.scalar(select(User).where(User.email == "demo@paytrix.local")):
        return
    user = User(email="demo@paytrix.local")
    merchant = Merchant(name="Paytrix Demo Store", trust_score=95)
    db.add_all([user, merchant])
    db.flush()
    db.add_all([
        Wallet(user_id=user.id, balance_paise=1_000_000),
        AuthorizationPolicy(user_id=user.id),
        Product(id="HP001", merchant_id=merchant.id, name="Paytrix Studio Headphones", category="electronics", price_paise=349_900, discount_paise=50_000, tax_bps=1_800, shipping_paise=0, stock=10, rating_milli=4_600, quality_score=90),
        Product(id="HP002", merchant_id=merchant.id, name="Paytrix Budget Headphones", category="electronics", price_paise=199_900, discount_paise=0, tax_bps=1_800, shipping_paise=0, stock=15, rating_milli=4_200, quality_score=72),
    ])
    db.commit()
