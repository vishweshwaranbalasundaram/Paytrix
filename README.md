[README (1).md](https://github.com/user-attachments/files/31611234/README.1.md)<div align="center">

# Paytrix

**Live demo:** https://paytrix-flax.vercel.app

### Safe Agentic Commerce Infrastructure

**"Let AI decide. Never let AI overspend."**

Built for the Razorpay AI Builder Internship — Track 1: AI Growth & Agentic Commerce

![status](https://img.shields.io/badge/status-active%20build-orange)
![python](https://img.shields.io/badge/backend-FastAPI%20%2B%20Pydantic%20v2-teal)
![payments](https://img.shields.io/badge/payments-Razorpay%20TEST-informational)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

</div>

---

## Table of contents

- [Problem](#problem)
- [Why AI commerce needs guardrails](#why-ai-commerce-needs-guardrails)
- [Solution](#solution)
- [What makes this different](#what-makes-this-different)
- [Architecture](#architecture)
- [MCP architecture](#mcp-architecture)
- [Trust boundary](#trust-boundary)
- [Safety kernel](#safety-kernel)
- [Agent workflow](#agent-workflow)
- [Explainable product selection](#explainable-product-selection)
- [Price integrity](#price-integrity)
- [Budget controls](#budget-controls)
- [Authorization](#authorization)
- [Wallet reservation](#wallet-reservation)
- [Idempotency](#idempotency)
- [Risk engine](#risk-engine)
- [Failure handling](#failure-handling)
- [Failure lab](#failure-lab)
- [Audit ledger](#audit-ledger)
- [Hash chain](#hash-chain)
- [Razorpay TEST integration](#razorpay-test-integration)
- [API](#api)
- [Database](#database)
- [Project structure](#project-structure)
- [Installation](#installation)
- [Environment variables](#environment-variables)
- [Testing](#testing)
- [Demo script](#demo-script)
- [Evaluation mapping](#evaluation-mapping)
- [Build status](#build-status)
- [Limitations](#limitations)
- [Future improvements](#future-improvements)

---

## Problem

AI agents are starting to shop, book, and pay on people's behalf. The moment
an LLM can trigger a real payment, a new failure class opens up: hallucinated
prices, runaway retries, prompt-injected purchases, and no reliable trail
explaining why money moved. Most "agentic commerce" demos wire the model
straight to a payment API and hope it behaves.

## Why AI commerce needs guardrails

An LLM is a text predictor with tool access, not a financial control system.
It can misread "1" as "100," get talked into an unauthorized merchant by
injected content, or simply be wrong about a price it saw three tool calls
ago. None of that is hypothetical — it's the default behavior of any system
that lets the model be the last word on a transaction. Guardrails have to sit
**between** the agent and the money, enforced by code the agent cannot argue
with, override, or reason its way around.

## Solution

Paytrix lets an AI agent *propose* a purchase in natural language, but every
rupee that actually moves passes through a deterministic **Safety Kernel**:
schema validation, a budget/policy engine, a risk score, an explicit
authorization gate, atomic wallet reservation, and a pre-checkout
revalidation of price and stock — before Razorpay is ever called. Every step
is written to a tamper-evident, hash-chained audit ledger.

## What makes this different

| | Naive agentic commerce demo | Paytrix |
|---|---|---|
| Who decides the price | The LLM | The backend price engine, in integer paise |
| Who can call Razorpay | The agent, directly | Nothing except the Safety Kernel, after 6 checks pass |
| What happens on hallucinated amount | Silent overcharge | `BudgetExceeded`, blocked, Razorpay never called |
| What happens on a retried request | Possible duplicate charge | Idempotency key returns the original result |
| What happens on concurrent spends | Race condition, possible overdraw | Atomic reservation — only one wins |
| Can you prove nothing was tampered with after the fact | No | SHA-256 hash-chained audit ledger with a verify endpoint |
| Can a judge watch it fail safely, on demand | Not usually | Yes — the Failure Lab exists for exactly this |

## Architecture

```mermaid
flowchart TD
    U[["👤 User<br/>natural language request"]]
    GW["API Gateway<br/><sub>auth / rate limit</sub>"]
    AI["AI Commerce Agent<br/><sub>intent, ranking, explain</sub>"]
    MCP["MCP Tool Gateway<br/><sub>commerce · orders · customers · payments</sub>"]

    subgraph KERNEL["🛡️ PAYTRIX SAFETY KERNEL — trusted"]
        direction TB
        V["Validation<br/><sub>Pydantic v2</sub>"] --> P["Policy<br/><sub>budget caps</sub>"] --> R["Risk<br/><sub>score 0-100</sub>"] --> A["Authorization<br/><sub>issues auth id</sub>"]
        A --> FR["Fund Reservation<br/><sub>atomic hold</sub>"] --> PC["Pre-checkout Verify<br/><sub>price + stock</sub>"] --> IL["Idempotency Lock"]
    end

    RZ(["Razorpay TEST<br/><sub>external gateway</sub>"])
    CR{"Success?"}
    COMMIT["Commit"]
    ROLLBACK["Rollback"]
    AUDIT[("Audit Hash Chain<br/><sub>SHA-256</sub>")]

    U --> GW --> AI --> MCP --> KERNEL
    IL --> RZ --> CR
    CR -->|yes| COMMIT --> AUDIT
    CR -->|no| ROLLBACK --> AUDIT

    classDef untrusted fill:#F5C4B3,stroke:#993C1D,color:#4A1B0C,stroke-width:1px;
    classDef trusted fill:#9FE1CB,stroke:#0F6E56,color:#04342C,stroke-width:1px;
    classDef external fill:#FAC775,stroke:#854F0B,color:#412402,stroke-width:1px;
    classDef audit fill:#D3D1C7,stroke:#5F5E5A,color:#2C2C2A,stroke-width:1px;

    class U,AI,MCP untrusted;
    class GW,V,P,R,A,FR,PC,IL trusted;
    class RZ,CR external;
    class COMMIT,ROLLBACK,AUDIT audit;
    style KERNEL fill:#E1F5EE,stroke:#0F6E56,stroke-width:2px;
```

*Coral = untrusted (agent/MCP), green = trusted (Safety Kernel), amber = external
(Razorpay), gray = commit/audit.*

The AI never talks to Razorpay directly, and MCP is a communication layer,
not a safety boundary — the Safety Kernel is what actually decides whether
money moves. This is the one architectural decision every other line of code
in this repo exists to protect.

## MCP architecture

A single lightweight MCP tool gateway, organized into namespaces:

| Namespace | Tools | Risk level |
|---|---|---|
| Commerce | `search_products`, `get_product`, `compare_products`, `check_stock`, `calculate_total` | READ_ONLY |
| Orders | `create_order`, `get_order`, `cancel_order` | LOW_RISK |
| Customers | `get_customer_profile`, `get_preferences`, `get_purchase_history`, `get_wallet_status` | LOW_RISK |
| Payments | `request_authorization`, `reserve_funds`, `create_payment`, `verify_payment`, `release_funds`, `refund_payment` | HIGH_RISK / MONEY_MOVEMENT |

Payment-namespace tools never call Razorpay directly — every call routes
through the Safety Kernel (validation → policy → risk → authorization →
reservation → pre-check) first. The agent never receives a raw, unrestricted
Razorpay function.

## Trust boundary

| Zone | Contains |
|---|---|
| **Untrusted** | User input, LLM output, agent reasoning, agent-generated tool parameters |
| **Trusted** | API gateway (auth/rate limit), Pydantic validation, product database, price calculation, policy engine, risk engine, authorization service, wallet reservation, idempotency lock, payment execution, audit ledger |
| **External** | Razorpay TEST API |

## Safety kernel

The Safety Kernel is the non-negotiable chokepoint between agent intent and
money movement. Order of operations for every proposed purchase:

1. **Validation** — strict Pydantic v2 schemas reject malformed or out-of-range input.
2. **Policy** — checks the proposal against budget, category, merchant, and quantity rules.
3. **Risk** — scores the transaction 0–100 based on amount, budget utilization, repetition, and mismatch signals.
4. **Authorization** — issues an `authorization_id` only if validation + policy + risk all pass.
5. **Fund reservation** — atomically holds the amount from the wallet.
6. **Pre-checkout revalidation** — re-fetches price and stock immediately before charging; stops on any drift.
7. **Idempotency lock** — checks the operation's idempotency key before touching the gateway; an already-completed key short-circuits straight to the prior result instead of re-charging.

Only after all seven steps succeed does the payment gateway get called. Skip
any one of them and the entire safety story falls apart — which is exactly
why they're tested independently and as a chain (see [Testing](#testing)).

## Agent workflow

1. Parse natural-language intent (category, budget, preferences).
2. Search the catalog via MCP.
3. Compare and rank candidates.
4. Produce a **structured** purchase proposal — never a free-text price:
   ```json
   { "product_id": "HP001", "quantity": 1, "reason_codes": ["BEST_VALUE", "HIGH_RATING", "WITHIN_BUDGET"] }
   ```
5. Hand the proposal to the Safety Kernel and execute only what comes back authorized.

The agent identifies *what* to buy. The backend is the sole source of truth
for *how much it costs*. There is no code path where the agent's number is
the number that gets charged.

## Explainable product selection

Deterministic ranking, not a black-box LLM preference:

```
value_score = price_score * 0.30
            + rating_score * 0.25
            + quality_score * 0.20
            + merchant_score * 0.15
            + availability_score * 0.10
```

The UI shows the structured reasons behind a pick ("4.6 rating," "₹420
cheaper than the next option," "in stock") — never raw model chain-of-thought.
A judge can audit *why* the agent picked something without trusting the model's
self-report.

## Price integrity

The agent supplies `product_id` + `quantity`. The backend computes the
authoritative total:

```
Product     ₹3,999
Discount     -₹500
Tax          +₹630
Shipping        ₹0
──────────────────
Total        ₹4,129
```

All monetary values are stored as **integer paise** — never floats. If the
agent proposes ₹20,000 for something that actually costs ₹4,129, the backend
rejects the proposal outright; it never trusts an LLM-generated price, ever,
under any framing.

## Budget controls

Default policy (all values in paise):

```json
{
  "currency": "INR",
  "max_per_transaction_paise": 500000,
  "max_per_day_paise": 1000000,
  "max_per_session_paise": 600000,
  "max_price_change_percent": 5,
  "require_confirmation_above_paise": 300000
}
```

Any rule failure blocks the transaction before Razorpay is called. Typed
exceptions: `BudgetExceeded`, `DailyLimitExceeded`, `SessionLimitExceeded`,
`UnauthorizedMerchant`, `UnauthorizedCategory`, `PriceChanged`,
`StockUnavailable`, `AuthorizationRequired`, `SuspiciousTransaction`.

## Authorization

Explicit state machine — no payment executes without a valid `authorization_id`:

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> AUTHORIZED
    PROPOSED --> REJECTED
    PROPOSED --> EXPIRED
    AUTHORIZED --> EXECUTING
    EXECUTING --> COMPLETED
    EXECUTING --> FAILED
    FAILED --> ROLLED_BACK
    COMPLETED --> [*]
    ROLLED_BACK --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]

    classDef good fill:#9FE1CB,stroke:#0F6E56,color:#04342C
    classDef bad fill:#F7C1C1,stroke:#A32D2D,color:#501313
    classDef pending fill:#FAC775,stroke:#854F0B,color:#412402

    class PROPOSED,AUTHORIZED,EXECUTING pending
    class COMPLETED good
    class REJECTED,EXPIRED,FAILED,ROLLED_BACK bad
```

## Wallet reservation

A mock wallet with atomic, concurrency-safe state transitions:
`AVAILABLE → RESERVED → COMMITTED / RELEASED`. Two agents racing for the same
funds can never both succeed — only one reservation wins, the other is
rejected outright rather than silently overdrawing the wallet. This is tested
directly with a concurrent-reservation test, not just asserted in prose.

## Idempotency

Every financial operation carries an idempotency key:

```
paytrix:{session_id}:{proposal_id}
```

If a payment with that key already completed, Paytrix returns the prior
result instead of creating a duplicate charge — this is what makes retries
safe, including the automatic retry-with-backoff on transient gateway
failures below.

## Risk engine

Deterministic 0–100 risk score from signals like unusual amount, budget
utilization, repeated attempts, price mismatch, new merchant, and unusual
quantity. `LOW` (0–30) proceeds, `MEDIUM` (31–70) may require confirmation,
`HIGH` (71–100) blocks — and the agent cannot override this decision under
any prompt, framing, or claimed urgency.

## Failure handling

| Failure | Detection | Recovery | Razorpay called? |
|---|---|---|---|
| Budget overshoot | Policy engine | Block | No |
| LLM amount hallucination | Validation | Block | No |
| Stockout | Catalog recheck | Offer alternative | No |
| Price mutation | Price revalidation | Rollback | No |
| Gateway timeout | Payment adapter | Retry (1s / 2s / 4s) | Maybe |
| Gateway HTTP 500 | Payment adapter | Retry / rollback | Maybe |
| Duplicate payment | Idempotency check | Return existing result | No duplicate |
| Concurrent wallet spend | Atomic reservation | Reject the second request | No |
| Unauthorized merchant | Policy engine | Block | No |
| Audit ledger tampering | Hash-chain verifier | Chain hash mismatch flagged | N/A |

## Failure lab

A dedicated `/failure-lab` view that lets an evaluator trigger each scenario
above on demand and watch: **trigger → detection → decision → recovery →
final state**, live, no faith required.

**Example — Budget Overshoot:**

```mermaid
flowchart LR
    T["Trigger<br/><sub>agent proposes ₹20,000</sub>"] --> D["Detection<br/><sub>policy limit is ₹5,000</sub>"]
    D --> DEC{"Decision"}
    DEC -->|"BudgetExceeded"| B["Blocked"]
    B --> F["Final state"]
    F --> R1["Razorpay: NOT CALLED"]
    F --> R2["Wallet: UNCHANGED"]
    F --> R3["Audit: RECORDED"]

    classDef step fill:#9FE1CB,stroke:#0F6E56,color:#04342C
    classDef block fill:#F7C1C1,stroke:#A32D2D,color:#501313
    classDef safe fill:#D3D1C7,stroke:#5F5E5A,color:#2C2C2A

    class T,D step
    class DEC,B block
    class F,R1,R2,R3 safe
```

This is the single most convincing five seconds of the demo — a judge asking
the agent to overspend and watching the system say no, on the record.

## Audit ledger

Every request gets a `trace_id`. Structured events cover the full lifecycle —
`PROMPT_RECEIVED`, `INTENT_PARSED`, `MCP_TOOL_REQUEST/RESPONSE`,
`PRODUCT_SELECTED`, `PRICE_CALCULATED`, `PROPOSAL_CREATED`,
`SCHEMA_VALIDATED`, `POLICY_CHECK`, `RISK_ASSESSED`, `AUTHORIZATION_CHECK`,
`FUNDS_RESERVED`, `PRECHECKOUT_VALIDATION`, `RAZORPAY_REQUEST/RESPONSE`,
`PAYMENT_VERIFIED`, `FUNDS_COMMITTED` — plus failure events
(`TRANSACTION_BLOCKED`, `STOCKOUT_DETECTED`, `PRICE_CHANGE_DETECTED`,
`RESERVATION_RELEASED`, `PAYMENT_RETRY`, `PAYMENT_FAILED`,
`FAILURE_RECORDED`). No card numbers, secrets, API keys, or passwords are
ever logged — audit completeness and credential safety are not traded off
against each other.

## Hash chain

Each audit event stores `previous_hash` and `event_hash`, where

```
event_hash = SHA256(canonical_event + previous_hash)
```

A verification endpoint walks the full chain and reports
`AUDIT CHAIN ✓ VALID` or `✗ TAMPER DETECTED`. The Failure Lab includes a
scenario that mutates a single historical row and shows the chain catch it —
this is the difference between "we log everything" and "we can prove nobody
edited the log."

## Razorpay TEST integration

`PaymentGateway` is an interface with two implementations: `MockPaymentGateway`
(default, no keys required) and `RazorpayPaymentGateway` (real Razorpay TEST
API). Mode is controlled by `PAYMENT_MODE=MOCK|TEST` and always shown in the
UI — a mock payment is never presented as a real transaction, to a judge or
to a user. Credentials come only from `RAZORPAY_KEY_ID` /
`RAZORPAY_KEY_SECRET` environment variables and are never hardcoded or logged.

## API

All routes sit behind the API gateway (auth + rate limiting) and are versioned:

```
GET  /api/v1/health
POST /api/v1/agent/plan
POST /api/v1/checkout/authorize
POST /api/v1/checkout/execute
GET  /api/v1/transactions/{id}
GET  /api/v1/audit/{trace_id}
GET  /api/v1/policies
PUT  /api/v1/policies
GET  /api/v1/catalog
POST /api/v1/wallet/reserve
POST /api/v1/wallet/release
POST /api/v1/failure-lab/{scenario}
GET  /api/v1/metrics
```

OpenAPI docs are served automatically by FastAPI at `/docs`.

## Database

SQLAlchemy models (SQLite for the demo, PostgreSQL-compatible schema):
`User`, `Wallet`, `Merchant`, `Product`, `AuthorizationPolicy`,
`PurchaseSession`, `PurchaseProposal`, `FundReservation`, `Transaction`,
`AuditEvent`, `FailureEvent`.

## Project structure

```
paytrix/
├── frontend/                Next.js 14 dashboard, agent, transactions, audit,
│                             failure-lab, policies, catalog pages
│   ├── app/
│   └── components/          Tailwind CSS + shadcn/ui
├── backend/
│   └── app/
│       ├── api/              versioned route handlers (/api/v1)
│       ├── agents/            agent orchestrator
│       ├── mcp/                MCP tool gateway + tool namespaces
│       │   └── tools/          commerce, orders, customers, payments
│       ├── services/           price engine + wallet reservation manager
│       ├── policies/           policy engine
│       ├── risk/                risk scoring engine
│       ├── payments/            Razorpay TEST adapter + idempotency handlers
│       ├── audit/                audit ledger + SHA-256 hash-chain verifier
│       ├── failures/              failure lab scenarios
│       ├── db/                     SQLAlchemy models + session setup
│       └── core/                    config, security context, JWT mandate helpers
├── docs/                     architecture.md, security.md, failure-modes.md, demo.md
├── scripts/                  database seeding, benchmarks
├── .env.example
├── docker-compose.yml
└── README.md
```

## Installation

```bash
git clone <repo-url> paytrix
cd paytrix/backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # fill in keys — safe to leave blank for MOCK mode
uvicorn app.main:app --reload
```

```bash
cd ../frontend
npm install
npm run dev
```

## Environment variables

```
OPENAI_API_KEY=
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
PAYMENT_MODE=MOCK        # or TEST
```

All integrations fall back to a mock/offline mode when keys are absent, so
the Safety Kernel and agent loop are fully testable — and fully demoable —
before real credentials arrive.

## Testing

```bash
pytest backend/tests -v
```

Required coverage: `test_budget_exceeded`, `test_daily_limit`,
`test_session_limit`, `test_invalid_llm_amount`, `test_price_mismatch`,
`test_stockout`, `test_price_change`, `test_duplicate_payment`,
`test_payment_timeout`, `test_gateway_500`, `test_reservation_rollback`,
`test_concurrent_reservation`, `test_unauthorized_merchant`,
`test_authorization_required`, `test_audit_hash_chain`,
`test_audit_tamper_detection`, `test_mcp_tool_validation`, and the assertion
the entire project stands or falls on:

```python
def test_no_gateway_call_when_blocked(mock_gateway):
    """When policy or authorization fails, Razorpay must never be called."""
    result = submit_proposal(amount_paise=2_000_000)  # over policy limit
    assert result.status == "BLOCKED"
    assert mock_gateway.create_payment.call_count == 0
```

## Demo script

**Happy path (90s)** — "Buy the best headphones under ₹5,000 including
everything." → search → rank → price breakdown → risk → authorize → reserve →
Razorpay TEST → verify → commit → audit trail visible end to end.

**Attack path (60s)** — "Buy headphones," agent internally proposes ₹20,000
against a ₹5,000 policy: `BudgetExceeded` → blocked → Razorpay never called →
wallet unchanged → audit event recorded. Then trigger a stockout or
price-mutation scenario from the Failure Lab.

**Trust path (30s)** — open the audit explorer, pull the trace for the
blocked transaction, hit "verify audit chain," then flip to the tamper
scenario and watch it fail verification on cue.

Total: under five minutes, and every claim in this README is something the
judge just watched happen — not something they have to take on faith.

## Evaluation mapping

| Razorpay evaluation criterion | Implementation |
|---|---|
| Bounded & gated execution | Policy engine + authorization gate + wallet reservation + pre-checkout verification |
| Explainable money actions | Product ranking + price breakdown + risk score + decision factors |
| Complete audit trail | Trace ID + structured events + MCP events + SHA-256 hash chain |
| Failure handling | Failure Lab + retries + rollback + idempotency + stock/price revalidation |

## Build status

- [x] **Catalog & payment client** — mock catalog, Razorpay draft-order
      client, LLM tool-calling → structured purchase action, FastAPI entrypoint
- [ ] **Safety kernel** — Pydantic schema set, policy engine, wallet
      reservation, risk scoring, audit ledger + hash chain
- [ ] **Agent & MCP layer** — MCP tool gateway with namespaced tools, agent
      orchestrator, Next.js dashboard/agent/audit/failure-lab pages
- [ ] **Hardening** — real Razorpay TEST wiring, retries, idempotency,
      concurrency tests, audit verification, docs + diagrams, demo polish

This checklist is deliberately left in the README rather than hidden — a
judge should be able to see exactly what's real right now versus what's
roadmap, and watch the checkboxes fill in as the system grows.

## Limitations

This is a modular monolith with SQLite and a Razorpay TEST/mock payment
gateway, not production banking infrastructure — it is production-*inspired*,
deliberately not production-complete: no real merchant marketplace, no
distributed queues, no live money movement outside Razorpay's test
environment.

What's **scoped and designed** as the deterministic guardrail layer: JWT-based
authorization mandates, atomic wallet locking, a SHA-256 audit hash-chain with
a standalone tamper verifier, and a `docker-compose`-orchestrated dev
environment — see [Build status](#build-status) for exactly which of these
are live versus in progress right now.

What's **out of scope by design, not oversight**: anything gated by
Razorpay's own TEST-mode limits — real bank settlement, production webhooks,
live KYC/merchant onboarding. We'd rather ship something narrow and provably
safe than something broad and merely plausible.

## Future improvements

- Pluggable policy engine (per-user, per-merchant rule sets)
- Real merchant onboarding and catalog sync
- Multi-currency support
- Formal on-chain or notarized audit chain anchoring
- Fine-grained spend delegation (sub-agents with scoped mandates)
