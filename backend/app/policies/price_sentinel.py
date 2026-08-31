"""Fair-pricing guard using integer paise inputs."""

class PriceScalpingSentinel:
    MAX_MARKUP_PERCENT = 10.0

    @classmethod
    def verify_fair_pricing(cls, proposed_price_paise: int, baseline_7d_avg_paise: int) -> tuple[bool, float]:
        if proposed_price_paise < 0 or baseline_7d_avg_paise <= 0:
            raise ValueError("Prices must be non-negative and baseline must be positive")
        markup_pct = round((proposed_price_paise - baseline_7d_avg_paise) * 100.0 / baseline_7d_avg_paise, 2)
        return markup_pct <= cls.MAX_MARKUP_PERCENT, markup_pct
