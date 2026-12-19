# BuildBridge

**Plan • Discover • Purchase**: everything you need, all in one place.

BuildBridge helps people start a business, plan an event or build a project. Pick a project type, get a tailored requirements checklist and budget, find suppliers on a map, compare prices, request quotations and place orders.

Three modules share one supplier marketplace: **Business**, **Events** and **Construction**.

## Features

| Area | Status |
|---|---|
| Homepage, three module pages, autocomplete search | Working (front end) |
| Requirements generator (type-specific for Cafe, Bakery, Restaurant, Wedding; module defaults for the rest) | Working (front end) |
| Checklist with progress, category budget and remaining amount | Working (front end) |
| Shared supplier marketplace, price comparison, sorting by price, distance and rating | Working (front end, sample data) |
| Supplier map: world map, nearby view, selected supplier, satellite view | Working (see notes) |
| Cart split into separate supplier orders, quotations, order tracking timeline | Working (front end) |
| Demo login and sign-up (customer or supplier) | Browser-only demo |
| Flask API: accounts, roles, product search, quotations, checkout, Razorpay verification, order status, admin verification | Written, not yet connected to the front end |
| Supplier and admin dashboards, Razorpay checkout popup | Not built yet |

## Project structure

```
buildbridge/
├── README.md
├── frontend/
│   └── index.html            single-page app (HTML, CSS, JavaScript)
└── backend/
    ├── app.py                Flask API
    ├── requirements.txt
    └── database/
        ├── schema.sql        17 tables
        └── seed_data.sql     SAMPLE suppliers and products
```

## Run it

Requires Python 3.9+.

```bash
cd backend
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# Mac/Linux:            source .venv/bin/activate
pip install -r requirements.txt

# optional (Windows PowerShell uses $env:NAME="value")
export SECRET_KEY=any-long-random-text
export RAZORPAY_KEY_ID=rzp_test_xxx
export RAZORPAY_KEY_SECRET=xxx

python app.py
```

Open http://127.0.0.1:5000. The SQLite database is created on first run. To reset it, stop the server and delete `backend/database/buildbridge.db`.

To view only the front end, open `frontend/index.html` in a browser or with the VS Code Live Server extension.

## API overview

| Method and path | Who | Purpose |
|---|---|---|
| `POST /api/register`, `/api/login`, `/api/logout` | anyone | Accounts (passwords are hashed) |
| `GET /api/products?q=&lat=&lng=&sort=` | anyone | Search, sort by price, distance or rating |
| `POST /api/supplier/products` | supplier | Add a listing |
| `POST /api/supplier/address` | supplier | Save address; coordinates come from OpenStreetMap Nominatim, or stay empty |
| `POST /api/quotes`, `GET /api/quotes` | customer, supplier | Request and list quotations |
| `POST /api/quotes/<id>/respond` | supplier | Submit a quotation |
| `POST /api/quotes/<id>/decision` | customer | Accept or reject |
| `POST /api/checkout` | customer | Create one order per supplier and a Razorpay order |
| `POST /api/payments/verify` | customer | Marks Paid only after the Razorpay signature checks out |
| `GET /api/orders`, `POST /api/orders/<id>/status` | all roles, supplier | Track and update orders |
| `POST /api/admin/suppliers/<id>/verify` | admin | Verify a supplier |

Checkout prices come from the database, never from the browser. There is no admin sign-up route, so create the first admin row by hand (hash the password with `werkzeug.security.generate_password_hash`).

## Important notes

- **Sample data:** all suppliers, addresses, map positions and prices are invented demo data, not real businesses. Estimated costs in the requirements pages are estimates, not supplier prices. Replace the seed data with real, verified suppliers before real use.
- **Maps:** supplier coordinates are stored but never shown in the supplier details. A supplier without a location shows "Location not available".
- **Satellite view:** it uses Leaflet and Esri World Imagery tiles, so it needs internet access. Check Esri's terms for your use. Where tiles can't load, the page falls back to the schematic map.
- **Payments:** use Razorpay **test** keys only. Keep keys in environment variables and never commit them.
- **Front end and backend are not yet linked:** the page saves login, cart, quotes and orders in the browser only.
- **Testing:** the front end was checked in a headless browser. The API has been compile-checked only; test it with Postman before relying on it.

## Roadmap

1. Connect the front end to the `/api` routes.
2. Customer, supplier and admin dashboards.
3. Razorpay checkout popup and a test payment flow.
4. Street-level Leaflet map for every view.
5. Real supplier onboarding with address lookup.

## Team

- Member 1: front end
- Member 2: backend and database

## Repository

https://github.com/YOUR-USERNAME/YOUR-REPO
