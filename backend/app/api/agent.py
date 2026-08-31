from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session
from app.audit.ledger import AuditLedger
from app.db.database import get_db
from app.policies.intent_engine import IntentEngine, IntentEnvelope, PurchaseProposal

router=APIRouter(prefix="/api/v1/agent",tags=["agent"])
class CheckoutRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    user_prompt:str; intent_envelope:IntentEnvelope; proposal:PurchaseProposal
@router.post("/checkout")
def checkout(request:CheckoutRequest, db:Session=Depends(get_db)):
    trace_id=str(uuid4()); result=IntentEngine.calculate_alignment(request.intent_envelope,request.proposal); ledger=AuditLedger(db)
    ledger.append(trace_id,"INTENT_EVALUATED","SAFETY_KERNEL",result.autonomy_level,request.proposal.price_paise,result.status_code)
    if result.autonomy_level=="BLOCKED":
        ledger.append(trace_id,"INTENT_DRIFT_INTERCEPTED","SAFETY_KERNEL","BLOCKED",request.proposal.price_paise,result.status_code); db.commit()
        raise HTTPException(402,{"status":"BLOCKED","reason":"Intent Drift or Budget Ceiling Exceeded","alignment_score":result.alignment_score_pct,"razorpay_called":False,"trace_id":trace_id})
    db.commit()
    return {"status":result.autonomy_level,"alignment_score":result.alignment_score_pct,"trace_id":trace_id,"razorpay_called":False,"next_action":"step_up_confirmation" if result.autonomy_level=="REQUIRE_CONFIRMATION" else "safety_kernel_authorization"}
