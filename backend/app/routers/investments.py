"""
FinSage AI — Investment & SIP Learning Module Router
Deterministic mathematical financial calculators & educational literacy resources.
Outputs are explicitly labeled as illustrative mathematical estimates, not guaranteed returns or regulated advice.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.features import InvestmentCalcRequest

router = APIRouter(prefix="/api/v1/investments", tags=["Investment Learning"])

DISCLAIMER = (
    "Illustrative mathematical estimate only. Returns are not guaranteed, and this "
    "educational tool does not constitute regulated personalized investment advice."
)


@router.post("/calculate")
def calculate_investment(
    payload: InvestmentCalcRequest,
    _: User = Depends(get_current_user),
):
    r_annual = payload.annual_rate_pct / 100.0
    years = payload.years
    yearly_schedule = []

    if payload.calc_type == "sip":
        if not payload.monthly_investment:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="monthly_investment is required for SIP calculation")
        p = payload.monthly_investment
        r_month = r_annual / 12.0
        total_invested = 0.0
        balance = 0.0
        for yr in range(1, years + 1):
            for _ in range(12):
                balance = (balance + p) * (1.0 + r_month)
                total_invested += p
            yearly_schedule.append({
                "year": yr,
                "invested": round(total_invested, 2),
                "estimated_value": round(balance, 2),
                "estimated_gains": round(balance - total_invested, 2),
            })
        return {
            "calc_type": "sip",
            "total_invested": round(total_invested, 2),
            "estimated_value": round(balance, 2),
            "estimated_gains": round(balance - total_invested, 2),
            "yearly_schedule": yearly_schedule,
            "calculation_type": "deterministic_financial_math",
            "disclaimer": DISCLAIMER,
        }

    if payload.calc_type in ("lumpsum", "compound"):
        if payload.principal is None or payload.principal <= 0:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="principal > 0 is required")
        principal = payload.principal
        n = payload.compounding_frequency if payload.calc_type == "compound" else 1
        for yr in range(1, years + 1):
            val = principal * ((1.0 + r_annual / n) ** (n * yr))
            yearly_schedule.append({
                "year": yr,
                "invested": round(principal, 2),
                "estimated_value": round(val, 2),
                "estimated_gains": round(val - principal, 2),
            })
        final_val = yearly_schedule[-1]["estimated_value"]
        return {
            "calc_type": payload.calc_type,
            "total_invested": round(principal, 2),
            "estimated_value": final_val,
            "estimated_gains": round(final_val - principal, 2),
            "yearly_schedule": yearly_schedule,
            "calculation_type": "deterministic_financial_math",
            "disclaimer": DISCLAIMER,
        }

    # Goal SIP calculator: monthly SIP needed to reach target_amount
    if not payload.target_amount:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="target_amount is required for goal calculation")
    target = payload.target_amount
    r_month = r_annual / 12.0
    months = years * 12
    factor = (((1.0 + r_month) ** months - 1.0) / r_month) * (1.0 + r_month) if r_month > 0 else float(months)
    required_monthly_sip = target / factor

    balance = 0.0
    invested = 0.0
    for yr in range(1, years + 1):
        for _ in range(12):
            balance = (balance + required_monthly_sip) * (1.0 + r_month)
            invested += required_monthly_sip
        yearly_schedule.append({
            "year": yr,
            "invested": round(invested, 2),
            "estimated_value": round(balance, 2),
            "estimated_gains": round(balance - invested, 2),
        })

    return {
        "calc_type": "goal",
        "target_amount": round(target, 2),
        "required_monthly_sip": round(required_monthly_sip, 2),
        "total_invested": round(invested, 2),
        "estimated_value": round(balance, 2),
        "estimated_gains": round(balance - invested, 2),
        "yearly_schedule": yearly_schedule,
        "calculation_type": "deterministic_financial_math",
        "disclaimer": DISCLAIMER,
    }


@router.get("/resources")
def get_literacy_resources(_: User = Depends(get_current_user)):
    return {
        "disclaimer": DISCLAIMER,
        "topics": [
            {
                "id": "sip-basics",
                "title": "Systematic Investment Plan (SIP) & Rupee-Cost Averaging",
                "level": "Beginner",
                "summary": "Investing a fixed sum monthly buys more units when prices dip and fewer when prices rise, smoothing market volatility over long horizons.",
                "key_takeaways": [
                    "Consistency matters more than timing market bottoms.",
                    "Even modest monthly amounts compound significantly over 10-20 years.",
                    "Align equity-oriented SIPs with goals at least 5+ years away.",
                ],
            },
            {
                "id": "emergency-fund",
                "title": "Building an Emergency Buffer First",
                "level": "Foundation",
                "summary": "Maintain 3 to 6 months of essential expenses in liquid, low-risk instruments before taking market risk.",
                "key_takeaways": [
                    "Prevents forced withdrawals during market downturns.",
                    "Separate emergency reserves from everyday spending accounts.",
                ],
            },
            {
                "id": "risk-return",
                "title": "Risk, Volatility & Asset Allocation",
                "level": "Intermediate",
                "summary": "Higher long-term expected returns typically involve higher short-term volatility; diversification balances drawdowns.",
                "key_takeaways": [
                    "Short-term goals (<3 years) favor capital preservation over volatile growth.",
                    "Inflation erodes idle cash purchasing power over multi-year periods.",
                ],
            },
            {
                "id": "compounding",
                "title": "Power of Compounding & Time Horizon",
                "level": "Beginner",
                "summary": "Starting earlier exponentially reduces the monthly savings burden required to reach a target corpus.",
                "key_takeaways": [
                    "Reinvesting returns generates growth on prior growth.",
                    "Delaying by 5 years often requires significantly higher monthly contributions.",
                ],
            },
        ],
    }
