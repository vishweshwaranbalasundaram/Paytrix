from fastapi import Request, status
from fastapi.responses import JSONResponse

class X402PaymentRequiredException(Exception):
    def __init__(self, trace_id: str, detail: str, score: float, required_action: str):
        self.trace_id, self.detail, self.score, self.required_action = trace_id, detail, score, required_action

def register_x402_handler(app) -> None:
    @app.exception_handler(X402PaymentRequiredException)
    async def x402(_: Request, exc: X402PaymentRequiredException):
        return JSONResponse(status.HTTP_402_PAYMENT_REQUIRED, headers={"X-PAYTRIX-PROTOCOL":"x402/v1", "X-PAYTRIX-TRACE-ID":exc.trace_id}, content={"protocol":"X402_AGENT_PAYMENT_REQUIRED", "error_code":"INTENT_STEP_UP_REQUIRED", "message":exc.detail, "intent_alignment_score_pct":exc.score, "required_action":exc.required_action, "razorpay_gateway_called":False})
