from dataclasses import dataclass

@dataclass
class PaytrixError(Exception):
    code: str; message: str; retryable: bool = False; status_code: int = 400
class BudgetExceeded(PaytrixError):
    def __init__(self): super().__init__("BUDGET_EXCEEDED", "Transaction exceeds the authorized spending limit.")
class DailyLimitExceeded(PaytrixError):
    def __init__(self): super().__init__("DAILY_LIMIT_EXCEEDED", "Daily spending limit would be exceeded.")
class SessionLimitExceeded(PaytrixError):
    def __init__(self): super().__init__("SESSION_LIMIT_EXCEEDED", "Session spending limit would be exceeded.")
class UnauthorizedMerchant(PaytrixError):
    def __init__(self): super().__init__("UNAUTHORIZED_MERCHANT", "Merchant is not authorized by policy.")
class UnauthorizedCategory(PaytrixError):
    def __init__(self): super().__init__("UNAUTHORIZED_CATEGORY", "Product category is not authorized by policy.")
class QuantityLimitExceeded(PaytrixError):
    def __init__(self): super().__init__("QUANTITY_LIMIT_EXCEEDED", "Quantity exceeds policy.")
class PriceChanged(PaytrixError):
    def __init__(self): super().__init__("PRICE_CHANGED", "Authoritative price changed beyond policy tolerance.")
class StockUnavailable(PaytrixError):
    def __init__(self): super().__init__("STOCK_UNAVAILABLE", "Product is no longer in stock.")
class AuthorizationRequired(PaytrixError):
    def __init__(self): super().__init__("AUTHORIZATION_REQUIRED", "A valid authorization is required.", status_code=403)
class SuspiciousTransaction(PaytrixError):
    def __init__(self): super().__init__("SUSPICIOUS_TRANSACTION", "Transaction was blocked by the risk engine.", status_code=403)
class InsufficientFunds(PaytrixError):
    def __init__(self): super().__init__("INSUFFICIENT_FUNDS", "Wallet has insufficient available funds.")
class DuplicateInProgress(PaytrixError):
    def __init__(self): super().__init__("DUPLICATE_IN_PROGRESS", "Duplicate request is already executing.", True, 409)
