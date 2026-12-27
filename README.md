
# Linda Bread

Linda Bread is a practical entrepreneurship project combining business management knowledge, software-development and IT skills, and culinary art.

The first phase, **Linda Baklava**, applies these areas to a real small-batch Turkish baklava business in Braga, Portugal. The project includes product development, pricing, capacity planning, customer ordering, payment verification, and operational administration.

## Project Overview

Customers can reserve handmade baklava by selecting:

- Baklava fillings: Walnut, Pistachio, or Mixed
- An available production date
- Any combination of product quantities

The application calculates each product subtotal, applies the three-dish pricing rules, checks shared daily production capacity, and calculates the complete order total.

Customers can then review the order, continue to payment, upload a payment screenshot or a PDF payment proof, and check the order status using the generated order code.

## Main Features

### Customer Features

- Responsive customer interface
- Multi-product baklava reservations
- Live product subtotal and total calculations
- Shared daily-capacity validation
- Production-date availability
- Order editing before payment is reported
- MB WAY payment instructions
- Payment-proof upload
- Order confirmation
- Order-status lookup
- About and FAQ pages
- Responsive product photography
- WhatsApp contact support

### Admin Features

- Protected admin login
- Orders dashboard
- Search and filtering
- Instant table sorting
- Payment-proof review
- Payment reporting
- Order approval and rejection
- Rejection reasons
- Administrative correction actions
- Daily production-capacity management
- Active and inactive production dates
- Advance capacity planning
- Protection against reducing capacity below existing commitments
- Editable payment and contact settings

## Products and Pricing

The price is calculated based on the ingredients and decided by pricing science. 

| Product | Approximate quantity | One dish | Three dishes |
|---|---:|---:|---:|
| Walnut Baklava | 180 ± 10 g | €9 | €25 |
| Mixed Baklava | 180 ± 10 g | €11 | €31 |
| Pistachio Baklava | 180 ± 10 g | €13 | €37 |

The three-dish price is applied separately to each baklava variety.

## Technology

- Python
- Flask
- Flask-SQLAlchemy
- Flask-Migrate
- Flask-Login
- Flask-WTF and CSRF protection
- SQLite
- Jinja templates
- HTML
- CSS
- Vanilla JavaScript
- Pillow for image validation and processing

## Order Workflow

```text
Customer reservation
        ↓
Product and price calculation
        ↓
Shared capacity validation
        ↓
Payment instructions
        ↓
Payment proof upload
        ↓
Pending verification
        ↓
Admin approval or rejection
        ↓
Customer order-status lookup
```

## Production-Capacity Logic

Capacity is managed as the total number of baklava dishes that can be produced on a given date.

The customer may select any combination of Walnut, Mixed, and Pistachio Baklava, provided that the combined quantity does not exceed the remaining capacity.

The system distinguishes between:

- Approved commitments
- Payments pending verification
- Remaining capacity
- Active and inactive production dates
- Current booking dates
- Advance planning dates

The administrator cannot reduce capacity below approved and pending-verification commitments.

## Local Development

### 1. Clone the repository

```powershell
git clone https://github.com/mahdavis2024/linda-bread-app.git
cd linda-bread-app
```

### 2. Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install the project dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file in the project root:

```text
SECRET_KEY=replace-with-a-secure-random-value
```

The `.env` file must not be committed to GitHub.

### 5. Apply database migrations

```powershell
python -m flask --app app db upgrade
```

### 6. Start the development server

```powershell
python -m flask --app app run
```

Open the local address displayed by Flask.

For local testing from another device on the same trusted network:

```powershell
python -m flask --app app run --host=0.0.0.0
```

The Flask development server is intended only for local development and testing.

## Project Structure

```text
linda-bread-app/
├── app.py
├── validation.py
├── migrations/
├── static/
│   ├── images/
│   ├── admin_orders.js
│   └── style.css
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── reserve.html
│   ├── edit_order.html
│   ├── payment.html
│   ├── confirmation.html
│   ├── order_status.html
│   ├── about.html
│   ├── faq.html
│   └── admin_*.html
└── README.md
```

## Current Status

The application is under active development in preparation for its first small-scale launch.

The main reservation, payment-reporting, order-management, capacity-management, and customer-status workflows are implemented. Production deployment configuration and final end-to-end testing remain in progress.

## Project Background

Linda Baklava began as a practical exploration of the connection between business, programming, and entrepreneurship.

The project applies business planning and software-development skills to a real small-batch food venture, including product pricing, capacity planning, customer ordering, payment verification, and operational administration.

## Author

Developed by Maliheh Mahdavi Sefat as a personal entrepreneurship and software-development project in Braga, Portugal.