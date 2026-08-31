"""Deterministic, explainable offer selection; never uses LLM reasoning."""
from typing import Any


def evaluate_merchant_offers(offers: list[dict[str, Any]]) -> dict[str, Any]:
    if not offers:
        return {"selected_offer": None, "selection_matrix": []}
    required = {"merchant_id", "price_paise", "merchant_trust_score", "warranty_months"}
    if any(not required.issubset(offer) for offer in offers):
        raise ValueError("Every offer requires merchant_id, price_paise, merchant_trust_score, warranty_months")
    lowest = min(int(offer["price_paise"]) for offer in offers)
    matrix = []
    for offer in offers:
        price = int(offer["price_paise"])
        savings = 100.0 * (max(int(item["price_paise"]) for item in offers) - price) / max(1, max(int(item["price_paise"]) for item in offers) - lowest)
        trust = float(offer["merchant_trust_score"])
        warranty = min(100.0, float(offer["warranty_months"]) * 100 / 24)
        score = round(savings*.40 + trust*.35 + warranty*.25, 2)
        matrix.append({"merchant_id":offer["merchant_id"], "price_paise":price, "price_savings_score":round(savings,2), "merchant_trust_score":trust, "warranty_bonus_score":round(warranty,2), "value_score":score})
    matrix.sort(key=lambda row: (-row["value_score"], row["price_paise"], row["merchant_id"]))
    return {"selected_offer": matrix[0], "selection_matrix": matrix, "reason_codes":["BEST_VALUE_SCORE", "DETERMINISTIC_RANKING"]}
