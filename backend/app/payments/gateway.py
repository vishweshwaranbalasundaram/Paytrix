from uuid import uuid4

class MockPaymentGateway:
    mode="MOCK"
    def __init__(self): self.calls=0
    def create_payment(self, amount_paise:int, idempotency_key:str)->dict:
        self.calls+=1; return {"payment_id":f"mock_{uuid4().hex}","amount_paise":amount_paise}
    def verify_payment(self, payment_id:str)->bool: return payment_id.startswith("mock_")
