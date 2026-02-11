# WebGate – AI Traffic Detection & Revenue Sharing Platform

> *"This system keeps the web free for humans while enabling automated AI systems to compensate content creators through usage-based royalties."*

---

## What It Does

| Actor | Experience |
|-------|-----------|
| **Human visitor** | Browses freely – zero friction, no paywall, no CAPTCHA |
| **AI agent / scraper** | Detected automatically, must pay per-request via API token |
| **Website owner** | Earns royalties from AI traffic without lifting a finger |

## Architecture

```
┌──────────────┐
│  Incoming     │
│  HTTP Request │
└──────┬───────┘
       ▼
┌──────────────────────┐
│  AI Detection Engine  │  ← multi-layer scoring (UA, headers, rate, IP …)
│  score 0 → 1          │
└──────┬───────────────┘
       ▼
┌──────────────────────┐
│  Enforcement Layer    │
│  human → pass         │
│  suspected → warn     │
│  confirmed → 402      │
└──────┬───────────────┘
       ▼
┌──────────────────────┐     ┌───────────────┐
│  AI Access Gateway    │────▶│ Revenue Split  │
│  POST /ai/scrape      │     │ 60% publisher  │
│  (token + credits)    │     │ 40% platform   │
└──────────────────────┘     └───────────────┘
```

## Quick Start

```bash
# Clone & enter
cd webgate

# Create virtual environment
python3 -m venv venv && source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# (Optional) copy env config
cp .env.example .env

# Run the server
python run.py
```

The server starts at **http://localhost:8000**.

- Interactive docs: http://localhost:8000/docs
- Dashboard: http://localhost:8000/dashboard

## API Walkthrough

### 1. Create an API token

```bash
curl -X POST http://localhost:8000/tokens/create \
  -H "Content-Type: application/json" \
  -d '{"name": "my-ai-agent"}'
```

Save the returned `token` – it won't be shown again.

### 2. Fund the token with credits

```bash
curl -X POST http://localhost:8000/fund \
  -H "Content-Type: application/json" \
  -d '{"token": "<YOUR_TOKEN>", "credits": 1000}'
```

### 3. Fetch a page (paid)

```bash
curl -X POST http://localhost:8000/ai/scrape \
  -H "Authorization: Bearer <YOUR_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

### 4. Check earnings for a domain

```bash
curl http://localhost:8000/publisher/example.com/earnings
```

### 5. Claim domain ownership (for payouts)

```bash
curl -X POST http://localhost:8000/publisher/claim \
  -H "Content-Type: application/json" \
  -d '{"domain": "example.com", "email": "owner@example.com"}'
```

## Detection Signals

| Signal | Weight | What It Measures |
|--------|--------|-----------------|
| User-Agent | 25% | Known bot strings, missing/short UA, browser markers |
| Accept headers | 15% | Accept, Accept-Language, Accept-Encoding richness |
| Sec-Fetch | 15% | Browser-only Sec-Fetch-Mode/Site/Dest headers |
| Request frequency | 20% | Requests per minute from same IP |
| IP heuristics | 10% | Datacenter vs residential IP ranges |
| Connection signals | 15% | Cookies, Referer, Upgrade-Insecure-Requests |

## Configuration

All settings can be overridden via environment variables or `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./webgate.db` | Database connection string |
| `CREDIT_COST_PER_PAGE` | `10` | Credits charged per page fetch |
| `CREDIT_PRICE_USD` | `0.001` | USD value per credit |
| `REVENUE_SHARE_PUBLISHER` | `0.60` | Publisher's share of paid requests |
| `DETECTION_THRESHOLD_SUSPECTED` | `0.40` | Score threshold for "suspected AI" |
| `DETECTION_THRESHOLD_CONFIRMED` | `0.70` | Score threshold for "confirmed AI" |

## Tech Stack

- **Backend**: Python 3.11+, FastAPI
- **Database**: SQLite (MVP) – swap to PostgreSQL via `DATABASE_URL`
- **ORM**: SQLAlchemy 2.0
- **Fetcher**: httpx (async)
- **Dashboard**: Jinja2 + Tailwind CSS (CDN)

## Project Structure

```
webgate/
├── run.py                  # Uvicorn entry point
├── requirements.txt
├── .env.example
├── app/
│   ├── main.py             # FastAPI app, middleware, routers
│   ├── config.py           # Pydantic settings
│   ├── database.py         # SQLAlchemy engine & session
│   ├── models.py           # ORM models
│   ├── schemas.py          # Pydantic request/response schemas
│   ├── detection.py        # Multi-layer AI detection engine
│   ├── middleware.py        # Detection enforcement middleware
│   ├── credits.py          # Token & credit operations
│   ├── scraper.py          # Page fetcher with caching
│   ├── revenue.py          # Revenue sharing logic
│   ├── routers/
│   │   ├── gateway.py      # POST /ai/scrape
│   │   ├── tokens.py       # Token CRUD
│   │   ├── funding.py      # POST /fund
│   │   ├── publisher.py    # Domain claim & earnings
│   │   └── dashboard.py    # HTML + JSON dashboard
│   └── templates/
│       └── dashboard.html  # Tailwind dashboard UI
```

## License

MIT
