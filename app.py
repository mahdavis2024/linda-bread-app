# Standard library imports

import os
import secrets
import string
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo


# Third-party imports
import click
from dotenv import load_dotenv
from flask import (
    Flask, 
    Response,
    flash,
    redirect, 
    render_template, 
    request, 
    send_file,
    url_for,
    session,
    abort
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_
from flask_migrate import Migrate
from flask_login import (
    LoginManager,
    UserMixin,
    login_required,
    login_user,
    logout_user
)
from flask_wtf.csrf import CSRFProtect
from flask_babel import (
    Babel,
    gettext as _,
    lazy_gettext as _l
)
from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)
from werkzeug.exceptions import RequestEntityTooLarge
from PIL import Image, UnidentifiedImageError

from validation import validate_order_fields



# Application configuration
load_dotenv()

app = Flask(__name__)


SUPPORTED_LOCALES = {"en", "pt_PT"}

WEEKDAY_SHORT_NAMES = {
    0: _l("Mon"),
    1: _l("Tue"),
    2: _l("Wed"),
    3: _l("Thu"),
    4: _l("Fri"),
    5: _l("Sat"),
    6: _l("Sun")
}

app.config["BABEL_DEFAULT_LOCALE"] = "en"
app.config["BABEL_DEFAULT_TIMEZONE"] = (
    "Europe/Lisbon"
)

app.config["PUBLIC_SITE_URL"] = (
    "https://lindabread.shop"
)

app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]

app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024


# Persistent application data

DATA_FOLDER = Path(
    os.environ.get(
        "DATA_FOLDER",
        app.instance_path
    )
)

DATA_FOLDER.mkdir(
    parents=True,
    exist_ok=True
)

DATABASE_PATH = (
    DATA_FOLDER / "linda_bread.db"
)

app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"sqlite:///{DATABASE_PATH.as_posix()}"
)

UPLOAD_FOLDER = (
    DATA_FOLDER / "uploads"
)

UPLOAD_FOLDER.mkdir(
    parents=True,
    exist_ok=True
)


def select_locale():
    selected_locale = session.get(
        "locale",
        "en"
    )

    if selected_locale not in (
        SUPPORTED_LOCALES
    ):
        return "en"

    return selected_locale


# Flask extensions
db = SQLAlchemy(app)
migrate = Migrate(app, db)
csrf = CSRFProtect(app)

babel = Babel(
    app,
    locale_selector=select_locale
)

login_manager = LoginManager(app)
login_manager.login_view = "admin_login"


# Application constants
BAKLAVA_CATALOGUE = {
    "WALNUT": {
        "name": _l("Walnut Baklava"),
        "weight": "180 g",
        "single_price_cents": 900,
        "three_price_cents": 2500
    },
    "MIXED": {
        "name": _l("Mixed Baklava"),
        "weight": "180 g",
        "single_price_cents": 1100,
        "three_price_cents": 3100
    },
    "PISTACHIO": {
        "name": _l("Pistachio Baklava"),
        "weight": "180 g",
        "single_price_cents": 1300,
        "three_price_cents": 3700
    }
}


# Database models
class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    order_code = db.Column(
        db.String(7),
        unique=True,
        nullable=False
    )

    submission_token = db.Column(
        db.String(64),
        unique=True,
        nullable=True
    )

    customer_name = db.Column(
        db.String(100),
        nullable=False
    )

    phone = db.Column(
        db.String(30),
        nullable=False
    )

    walnut_quantity = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    mixed_quantity = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    pistachio_quantity = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    quantity = db.Column(
        db.Integer,
        nullable=False
    )

    amount_cents = db.Column(
        db.Integer,
        nullable=False
    )

    delivery_date = db.Column(
        db.Date,
        nullable=False
    )

    screenshot_path = db.Column(
        db.String(255),
        nullable=True
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="AWAITING_PAYMENT"
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    approved_at = db.Column(
        db.DateTime,
        nullable=True
    )

    rejected_at = db.Column(
        db.DateTime,
        nullable=True
    )

    rejection_reason = db.Column(
        db.String(255),
        nullable=True
    )


class Admin(UserMixin, db.Model):
    id = db.Column(
        db.Integer,
        primary_key=True
    )

    username = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )


class BusinessSettings(db.Model):
    id = db.Column(
        db.Integer,
        primary_key=True
    )

    mbway_number = db.Column(
        db.String(30),
        nullable=False
    )

    whatsapp_number = db.Column(
        db.String(30),
        nullable=False
    )


class DayCapacity(db.Model):
    id = db.Column(
        db.Integer,
        primary_key=True
    )

    production_date = db.Column(
        db.Date,
        unique=True,
        nullable=False
    )

    capacity_total = db.Column(
        db.Integer,
        nullable=False,
        default=21
    )

    capacity_used = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )



# Authentication helpers
@login_manager.user_loader
def load_admin(admin_id):
    return db.session.get(Admin, int(admin_id))

# Safe admin-bootstrap command
@app.cli.command("create-admin")
@click.option(
    "--username",
    envvar="ADMIN_USERNAME",
    required=True
)
@click.option(
    "--password",
    envvar="ADMIN_PASSWORD",
    required=True
)
def create_admin_command(
    username,
    password
):
    admin = db.session.execute(
        db.select(Admin).filter_by(
            username=username
        )
    ).scalar_one_or_none()

    password_hash = (
        generate_password_hash(
            password
        )
    )

    if admin is None:
        admin = Admin(
            username=username,
            password_hash=password_hash
        )

        db.session.add(admin)

        message = "Admin account created."

    else:
        admin.password_hash = password_hash
        message = "Admin account updated."

    db.session.commit()
    click.echo(message)

# Jinja template filters
@app.template_filter("portugal_datetime")
def format_portugal_datetime(value):
    if value is None:
        return ""

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    portugal_time = value.astimezone(
        ZoneInfo("Europe/Lisbon")
    )

    return portugal_time.strftime("%d-%m-%Y %H:%M")


# Application helper functions

def get_booking_window():
    today = date.today()
    minimum_date = today + timedelta(days=2)
    maximum_date = today + timedelta(days=14)

    return minimum_date, maximum_date


def ensure_booking_window_capacities(
    minimum_date,
    maximum_date
):
    current_date = minimum_date

    while current_date <= maximum_date:
        existing_capacity = db.session.execute(
            db.select(DayCapacity).filter_by(
                production_date=current_date
            )
        ).scalar_one_or_none()

        if existing_capacity is None:
            day_capacity = DayCapacity(
                production_date=current_date,
                capacity_total=21,
                capacity_used=0
            )

            db.session.add(day_capacity)

        current_date += timedelta(days=1)

    db.session.commit()


def generate_order_code():
    characters = string.ascii_uppercase + string.digits

    while True:
        order_code = "".join(
            secrets.choice(characters)
            for _ in range(7)
        )

        existing_order = db.session.execute(
            db.select(Order).filter_by(order_code=order_code)
        ).scalar_one_or_none()

        if existing_order is None:
            return order_code


def calculate_product_price_cents(
    product_code,
    quantity
):
    product = BAKLAVA_CATALOGUE[
        product_code
    ]

    groups_of_three, individual_dishes = divmod(
        quantity,
        3
    )

    return (
        groups_of_three
        * product["three_price_cents"]
        + individual_dishes
        * product["single_price_cents"]
    )

def calculate_order_price_cents(
    walnut_quantity,
    mixed_quantity,
    pistachio_quantity
):
    return (
        calculate_product_price_cents(
            "WALNUT",
            walnut_quantity
        )
        + calculate_product_price_cents(
            "MIXED",
            mixed_quantity
        )
        + calculate_product_price_cents(
            "PISTACHIO",
            pistachio_quantity
        )
    )


def build_order_summary(order):
    product_quantities = {
        "WALNUT": order.walnut_quantity,
        "MIXED": order.mixed_quantity,
        "PISTACHIO": order.pistachio_quantity
    }

    order_lines = []

    for (
        product_code,
        quantity
    ) in product_quantities.items():
        if quantity == 0:
            continue

        product = BAKLAVA_CATALOGUE[
            product_code
        ]

        line_amount_cents = (
            calculate_product_price_cents(
                product_code,
                quantity
            )
        )

        order_lines.append({
            "name": product["name"],
            "quantity": quantity,
            "amount_cents": line_amount_cents
        })

    return order_lines


def get_business_settings():
    settings = db.session.get(
        BusinessSettings,
        1
    )

    if settings is None:
        settings = BusinessSettings(
            id=1,
            mbway_number="",
            whatsapp_number=""
        )

        db.session.add(settings)
        db.session.commit()

    return settings


@app.context_processor
def inject_public_contact():
    settings = get_business_settings()

    whatsapp_digits = "".join(
        character
        for character in settings.whatsapp_number
        if character.isdigit()
    )

    return {
        "public_whatsapp_number": (
            settings.whatsapp_number
        ),
        "public_whatsapp_digits": (
            whatsapp_digits
        ),
        "public_site_url": app.config["PUBLIC_SITE_URL"]
    }


def get_available_booking_days(
    minimum_date,
    maximum_date
):
    capacities = db.session.execute(
        db.select(DayCapacity)
        .where(
            DayCapacity.production_date >= minimum_date,
            DayCapacity.production_date <= maximum_date
        )
        .order_by(DayCapacity.production_date)
    ).scalars().all()

    pending_orders = db.session.execute(
        db.select(Order).where(
            Order.delivery_date >= minimum_date,
            Order.delivery_date <= maximum_date,
            Order.status == "PENDING_VERIFICATION"
        )
    ).scalars().all()

    pending_quantities = {}

    for order in pending_orders:
        pending_quantities[order.delivery_date] = (
            pending_quantities.get(
                order.delivery_date,
                0
            )
            + order.quantity
        )

    available_days = []

    for day in capacities:
        pending_quantity = pending_quantities.get(
            day.production_date,
            0
        )

        remaining_capacity = (
            day.capacity_total
            - day.capacity_used
            - pending_quantity
        )

        remaining_capacity = max(
            remaining_capacity,
            0
        )

        available_days.append({
            "date_value": day.production_date.isoformat(),
            "weekday": day.production_date.strftime("%A"),
            "weekday_short": day.production_date.strftime("%a"),
            "weekday_short_localized": str(
                WEEKDAY_SHORT_NAMES[
                    day.production_date.weekday()
                ]
            ),
            "date_display": day.production_date.strftime("%d-%m-%Y"),
            "is_active": day.is_active,
            "is_available": (
                day.is_active
                and remaining_capacity > 0
            ),
            "capacity_total": day.capacity_total,
            "capacity_used": day.capacity_used,
            "pending_quantity": pending_quantity,
            "remaining_capacity": remaining_capacity,
            "sold_out": (
                remaining_capacity == 0 
                or not day.is_active
            )
        })

    return available_days


# Error handlers

@app.errorhandler(404)
def handle_page_not_found(error):
    return render_template(
        "error.html",
        title=_("Page Not Found"),
        error_code="404",
        error_heading=_("Page Not Found"),
        error_message=_(
            "The page you requested could not "
            "be found."
        ),
        error_guidance=_(
            "Check the address or return to "
            "the home page."
        ),
        meta_description=_(
            "Fresh handmade Turkish baklava "
            "in Braga, with walnut, mixed, "
            "and pistachio varieties."
        ),
        social_title=_(
            "Linda Baklava | Handmade "
            "Turkish Baklava in Braga"
        )
    ), 404


@app.errorhandler(RequestEntityTooLarge)
def handle_file_too_large(error):
    return render_template(
        "error.html",
        title=_("File Too Large"),
        error_code="413",
        error_heading=_("File Too Large"),
        error_message=_(
            "The payment proof is larger "
            "than the allowed 8 MB limit."
        ),
        error_guidance=_(
            "Choose a smaller file and try "
            "uploading it again."
        ),
        meta_description=_(
            "Fresh handmade Turkish baklava "
            "in Braga, with walnut, mixed, "
            "and pistachio varieties."
        ),
        social_title=_(
            "Linda Baklava | Handmade "
            "Turkish Baklava in Braga"
        )
    ), 413


@app.errorhandler(500)
def handle_internal_server_error(error):
    db.session.rollback()

    app.logger.exception(
        "Unexpected server error",
        exc_info=error
    )

    return render_template(
        "error.html",
        title=_("Something Went Wrong"),
        error_code="500",
        error_heading=_("Something Went Wrong"),
        error_message=_(
            "We could not complete your request "
            "because of an unexpected error."
        ),
        error_guidance=_(
            "Please wait a moment and try again."
        ),
        meta_description=_(
            "Fresh handmade Turkish baklava "
            "in Braga, with walnut, mixed, "
            "and pistachio varieties."
        ),
        social_title=_(
            "Linda Baklava | Handmade "
            "Turkish Baklava in Braga"
        )
    ), 500


# Localization routes
@app.route(
    "/language/<locale_code>",
    methods=["POST"]
)
def change_language(locale_code):
    if locale_code in SUPPORTED_LOCALES:
        session["locale"] = locale_code

    next_url = request.form.get(
        "next",
        ""
    ).strip()

    if (
        not next_url
        or not next_url.startswith("/")
        or next_url.startswith("//")
    ):
        next_url = url_for("home")

    return redirect(next_url)


# Public customer routes
@app.route("/")
def home():
    return render_template(
        "index.html",
        title="Linda Bread",
        meta_description=_(
            "Fresh handmade Turkish baklava "
            "in Braga, with walnut, mixed, "
            "and pistachio varieties."
        ),
        social_title=_(
            "Linda Baklava | Handmade "
            "Turkish Baklava in Braga"
        )
    )


@app.route("/reserve", methods=["GET", "POST"])
def reserve():
    minimum_date, maximum_date = (
        get_booking_window()
    )

    ensure_booking_window_capacities(
        minimum_date,
        maximum_date
    )

    available_days = (
        get_available_booking_days(
            minimum_date,
            maximum_date
        )
    )

    if request.method == "GET":
        submission_token = session.get(
            "reservation_submission_token",
            ""
        )

        if not submission_token:
            submission_token = (
                secrets.token_urlsafe(32)
            )

            session[
                "reservation_submission_token"
            ] = submission_token

    else:
        submission_token = request.form.get(
            "submission_token",
            ""
        ).strip()

    existing_order = None

    if submission_token:
        existing_order = db.session.execute(
            db.select(Order).filter_by(
                submission_token=submission_token
            )
        ).scalar_one_or_none()

    if (
        request.method == "POST"
        and existing_order is not None
    ):
        if (
            existing_order.status
            == "AWAITING_PAYMENT"
        ):
            return redirect(
                url_for(
                    "payment",
                    order_code=(
                        existing_order.order_code
                    )
                )
            )

        return redirect(
            url_for(
                "confirmation",
                order_code=(
                    existing_order.order_code
                )
            )
        )

    if request.method == "POST":
        session_token = session.get(
            "reservation_submission_token",
            ""
        )

        if (
            not submission_token
            or not session_token
            or not secrets.compare_digest(
                submission_token,
                session_token
            )
        ):
            session[
                "reservation_submission_token"
            ] = secrets.token_urlsafe(32)

            return redirect(
                url_for("reserve")
            )

        customer_name = request.form.get(
            "customer_name",
            ""
        ).strip()

        phone = request.form.get(
            "phone",
            ""
        ).strip()

        delivery_date = request.form.get(
            "delivery_date",
            ""
        ).strip()

        walnut_quantity = request.form.get(
            "walnut_quantity",
            "0"
        ).strip()

        mixed_quantity = request.form.get(
            "mixed_quantity",
            "0"
        ).strip()

        pistachio_quantity = request.form.get(
            "pistachio_quantity",
            "0"
        ).strip()

        validated_data, error = (
            validate_order_fields(
                customer_name=customer_name,
                phone=phone,
                delivery_date=delivery_date,
                walnut_quantity=(
                    walnut_quantity
                ),
                mixed_quantity=mixed_quantity,
                pistachio_quantity=(
                    pistachio_quantity
                ),
                minimum_date=minimum_date,
                maximum_date=maximum_date,
                available_days=available_days
            )
        )

        if error:
            return render_template(
                "reserve.html",
                title=_("Reserve Baklava"),
                error=error,
                customer_name=customer_name,
                phone=phone,
                delivery_date=delivery_date,
                walnut_quantity=(
                    walnut_quantity
                ),
                mixed_quantity=mixed_quantity,
                pistachio_quantity=(
                    pistachio_quantity
                ),
                catalogue=BAKLAVA_CATALOGUE,
                available_days=available_days,
                submission_token=(
                    submission_token
                ),
                existing_order=None,
                meta_description=_(
                    "Reserve handmade walnut, "
                    "mixed, or pistachio "
                    "baklava for an available "
                    "production date in Braga."
                ),
                social_title=_(
                    "Reserve Handmade Baklava "
                    "| Linda Baklava"
                )
            )

        customer_name = validated_data[
            "customer_name"
        ]

        phone = validated_data["phone"]

        delivery_date_value = (
            validated_data[
                "delivery_date_value"
            ]
        )

        walnut_quantity_number = (
            validated_data[
                "walnut_quantity_number"
            ]
        )

        mixed_quantity_number = (
            validated_data[
                "mixed_quantity_number"
            ]
        )

        pistachio_quantity_number = (
            validated_data[
                "pistachio_quantity_number"
            ]
        )

        quantity_number = validated_data[
            "quantity_number"
        ]

        amount_cents = (
            calculate_order_price_cents(
                walnut_quantity_number,
                mixed_quantity_number,
                pistachio_quantity_number
            )
        )

        order_code = generate_order_code()

        new_order = Order(
            order_code=order_code,
            submission_token=submission_token,
            customer_name=customer_name,
            phone=phone,
            walnut_quantity=(
                walnut_quantity_number
            ),
            mixed_quantity=(
                mixed_quantity_number
            ),
            pistachio_quantity=(
                pistachio_quantity_number
            ),
            quantity=quantity_number,
            amount_cents=amount_cents,
            delivery_date=delivery_date_value
        )

        db.session.add(new_order)
        db.session.commit()

        return redirect(
            url_for(
                "payment",
                order_code=order_code
            )
        )

    return render_template(
        "reserve.html",
        title=_("Reserve Baklava"),
        available_days=available_days,
        submission_token=submission_token,
        existing_order=existing_order,
        walnut_quantity="0",
        mixed_quantity="0",
        pistachio_quantity="0",
        catalogue=BAKLAVA_CATALOGUE,
        meta_description=_(
            "Reserve handmade walnut, mixed, "
            "or pistachio baklava for an "
            "available production date in Braga."
        ),
        social_title=_(
            "Reserve Handmade Baklava "
            "| Linda Baklava"
        )
    )


@app.route("/reserve/new")
def new_reservation():
    session[
        "reservation_submission_token"
    ] = secrets.token_urlsafe(32)

    return redirect(
        url_for("reserve")
    )



@app.route(
    "/payment/<order_code>",
    methods=["GET", "POST"]
)
@app.route(
    "/payment/<order_code>",
    methods=["GET", "POST"]
)
def payment(order_code):
    order = db.session.execute(
        db.select(Order).filter_by(
            order_code=order_code
        )
    ).scalar_one_or_none()

    if order is None:
        return _("Order not found."), 404

    settings = get_business_settings()

    if not settings.mbway_number:
        return _(
            "Payment settings are not configured."
        ), 503

    amount_text = (
        f"{order.amount_cents // 100}."
        f"{order.amount_cents % 100:02d}"
    )

    order_lines = build_order_summary(
        order
    )

    if request.method == "POST":
        payment_proof = request.files.get(
            "payment_proof"
        )

        if (
            payment_proof is None
            or not payment_proof.filename
        ):
            return render_template(
                "payment.html",
                title=_("Complete Payment"),
                order=order,
                settings=settings,
                amount=amount_text,
                order_lines=order_lines,
                error=_(
                    "Please select a payment "
                    "screenshot or PDF proof."
                )
            )

        original_filename = (
            payment_proof.filename.strip()
        )

        filename_lower = (
            original_filename.lower()
        )

        old_proof_filename = (
            order.screenshot_path
        )

        if filename_lower.endswith(".pdf"):
            payment_proof.stream.seek(0)

            pdf_signature = (
                payment_proof.stream.read(5)
            )

            payment_proof.stream.seek(0)

            if pdf_signature != b"%PDF-":
                return render_template(
                    "payment.html",
                    title=_("Complete Payment"),
                    order=order,
                    settings=settings,
                    amount=amount_text,
                    order_lines=order_lines,
                    error=_(
                        "The selected file is not "
                        "a valid PDF payment proof."
                    )
                )

            proof_filename = (
                f"{order.order_code}.pdf"
            )

            proof_path = (
                UPLOAD_FOLDER
                / proof_filename
            )

            payment_proof.save(
                proof_path
            )

        else:
            try:
                image = Image.open(
                    payment_proof.stream
                )

                image.verify()

                payment_proof.stream.seek(0)

                image = Image.open(
                    payment_proof.stream
                )

                image.load()

            except (
                UnidentifiedImageError,
                OSError
            ):
                return render_template(
                    "payment.html",
                    title=_("Complete Payment"),
                    order=order,
                    settings=settings,
                    amount=amount_text,
                    order_lines=order_lines,
                    error=_(
                        "The selected file is not "
                        "a valid image or PDF."
                    )
                )

            image.thumbnail(
                (1600, 1600)
            )

            if image.mode != "RGB":
                image = image.convert(
                    "RGB"
                )

            proof_filename = (
                f"{order.order_code}.webp"
            )

            proof_path = (
                UPLOAD_FOLDER
                / proof_filename
            )

            image.save(
                proof_path,
                "WEBP",
                quality=85
            )

        if (
            old_proof_filename
            and old_proof_filename
            != proof_filename
        ):
            old_proof_path = (
                UPLOAD_FOLDER
                / old_proof_filename
            )

            if old_proof_path.exists():
                old_proof_path.unlink()

        order.screenshot_path = (
            proof_filename
        )

        order.status = (
            "PENDING_VERIFICATION"
        )

        db.session.commit()

        return redirect(
            url_for(
                "confirmation",
                order_code=order.order_code
            )
        )

    return render_template(
        "payment.html",
        title=_("Complete Payment"),
        order=order,
        settings=settings,
        amount=amount_text,
        order_lines=order_lines
    )

@app.route("/order/<order_code>/edit", methods=["GET", "POST"])
def edit_order(order_code):
    order = db.session.execute(
        db.select(Order).filter_by(
            order_code=order_code
        )
    ).scalar_one_or_none()

    if order is None:
        return _("Order not found."), 404

    if order.status != "AWAITING_PAYMENT":
        flash(
                _("This order can no longer be edited.")
        )

        return redirect(
            url_for(
                "confirmation",
                order_code=order.order_code
            )
        )

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        phone = request.form.get("phone", "").strip()
        delivery_date = request.form.get("delivery_date", "").strip()
        walnut_quantity = request.form.get("walnut_quantity", "0").strip()
        mixed_quantity = request.form.get("mixed_quantity", "0").strip()
        pistachio_quantity = request.form.get("pistachio_quantity", "0").strip()

    else:
        customer_name = order.customer_name
        phone = order.phone
        delivery_date = order.delivery_date.isoformat()
        walnut_quantity = str(order.walnut_quantity)
        mixed_quantity = str(order.mixed_quantity)
        pistachio_quantity = str(order.pistachio_quantity)

    minimum_date, maximum_date = get_booking_window()

    ensure_booking_window_capacities(
        minimum_date,
        maximum_date
    )

    available_days = get_available_booking_days(
        minimum_date,
        maximum_date
    )

    if request.method == "POST":
        validated_data, error = validate_order_fields(
            customer_name=customer_name,
            phone=phone,
            delivery_date=delivery_date,
            walnut_quantity=walnut_quantity,
            mixed_quantity=mixed_quantity,
            pistachio_quantity=pistachio_quantity,
            minimum_date=minimum_date,
            maximum_date=maximum_date,
            available_days=available_days,
        )

        if error:
            return render_template(
                "edit_order.html",
                title=_("Edit Order"),
                order=order,
                available_days=available_days,
                customer_name=customer_name,
                phone=phone,
                delivery_date=delivery_date,
                walnut_quantity=walnut_quantity,
                mixed_quantity=mixed_quantity,
                pistachio_quantity=pistachio_quantity,
                catalogue=BAKLAVA_CATALOGUE,
                error=error
            )

        customer_name = validated_data["customer_name"]
        phone = validated_data["phone"]
        delivery_date_value = validated_data["delivery_date_value"]
        walnut_quantity_number = validated_data["walnut_quantity_number"]
        mixed_quantity_number = validated_data["mixed_quantity_number"]
        pistachio_quantity_number = validated_data["pistachio_quantity_number"]
        quantity_number = validated_data["quantity_number"]

        amount_cents = calculate_order_price_cents(
            walnut_quantity_number,
            mixed_quantity_number,
            pistachio_quantity_number
        )

        order.customer_name = customer_name
        order.phone = phone
        order.delivery_date = delivery_date_value
        order.quantity = quantity_number
        order.walnut_quantity = (walnut_quantity_number)
        order.mixed_quantity = (mixed_quantity_number)
        order.pistachio_quantity = (pistachio_quantity_number)
        order.amount_cents = amount_cents

        db.session.commit()

        return redirect(
            url_for(
                "payment",
                order_code=order.order_code
            )
        )   

    return render_template(
        "edit_order.html",
        title=_("Edit Order"),
        order=order,
        available_days=available_days,
        customer_name=customer_name,
        phone=phone,
        delivery_date=delivery_date,
        walnut_quantity=walnut_quantity,
        mixed_quantity=mixed_quantity,
        pistachio_quantity=pistachio_quantity,
        catalogue=BAKLAVA_CATALOGUE,
    )


@app.route("/confirmation/<order_code>")
def confirmation(order_code):
    order = db.session.execute(
        db.select(Order).filter_by(
            order_code=order_code
        )
    ).scalar_one_or_none()

    if order is None:
        return _("Order not found."), 404

    order_lines = build_order_summary(
        order
    )

    return render_template(
        "confirmation.html",
        title=_("Reservation Received"),
        order=order,
        order_lines=order_lines
    )


@app.route(
    "/order-status",
    methods=["GET", "POST"]
)
def order_status():
    order = None
    error = None
    searched_code = ""

    if request.method == "POST":
        searched_code = request.form.get(
            "order_code",
            ""
        ).strip().upper()

        if not searched_code:
            error = _(
                "Please enter your order code."
            )

        else:
            order = db.session.execute(
                db.select(Order).filter_by(
                    order_code=searched_code
                )
            ).scalar_one_or_none()

            if order is None:
                error = _(
                    "No order was found with that code. "
                    "Please check the code and try again."
                )

    order_lines = []

    if order is not None:
        order_lines = build_order_summary(
            order
        )

    return render_template(
        "order_status.html",
        title=_("Order Status"),
        order=order,
        order_lines=order_lines,
        error=error,
        searched_code=searched_code,
        meta_description=_(
            "Fresh handmade Turkish baklava "
            "in Braga, with walnut, mixed, "
            "and pistachio varieties."
        ),
        social_title=_(
            "Linda Baklava | Handmade "
            "Turkish Baklava in Braga"
        )
    )


@app.route("/about")
def about():
    return render_template(
        "about.html",
        title=_("About Linda Baklava"),
        meta_description=_(
            "Discover Linda Baklava, part "
            "of Linda Bread's project to "
            "share distinctive baking "
            "traditions and flavours from "
            "around the world."
        ),
        social_title=_(
            "About Linda Baklava "
            "| Linda Bread"
        )
    )


@app.route("/products")
def products():
    return render_template(
        "product.html",
        title=_("Our Products"),
        meta_description=_(
            "Explore handmade walnut, mixed, "
            "and pistachio Turkish baklava "
            "from Linda Baklava in Braga."
        ),
        social_title=_(
            "Our Baklava | Linda Baklava"
        )
    )


@app.route("/faq")
def faq():
    return render_template(
        "faq.html",
        title=_(
            "Frequently Asked Questions"
        ),
        meta_description=_(
            "Find information about Linda "
            "Baklava products, prices, "
            "ingredients, allergens, "
            "ordering, payment, and storage."
        ),
        social_title=_(
            "Linda Baklava Questions, "
            "Products, and Ordering"
        )
    )



# Site map route for Google Search Console
@app.route("/sitemap.xml")
def sitemap():
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", namespace)

    root = ET.Element(f"{{{namespace}}}urlset")
    site_url = app.config["PUBLIC_SITE_URL"].rstrip("/")

    for path in (
        "/",
        "/products",
        "/about",
        "/faq",
        "/reserve"
    ):
        entry = ET.SubElement(root, f"{{{namespace}}}url")
        ET.SubElement(
            entry,
            f"{{{namespace}}}loc"
        ).text = f"{site_url}{path}"

    xml_content = ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True
    )

    return Response(xml_content, mimetype="application/xml")


# Protected admin routes
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        admin = db.session.execute(
            db.select(Admin).filter_by(username=username)
        ).scalar_one_or_none()

        if admin is None or not check_password_hash(
            admin.password_hash,
            password
        ):
            return render_template(
                "admin_login.html",
                title="Admin Login",
                error="Invalid username or password.",
                username=username
            )

        login_user(admin)

        return redirect(
            url_for("admin_orders")
        )

    return render_template(
        "admin_login.html",
        title="Admin Login"
    )


@app.route("/admin/logout", methods=["POST"])
@login_required
def admin_logout():
    logout_user()

    return redirect(
        url_for("admin_login")
    )


@app.route("/admin/orders")
@login_required
def admin_orders():

    search_text = request.args.get(
        "search",
        ""
    ).strip()

    status_filter = request.args.get(
        "status",
        ""
    ).strip()

    delivery_date_filter = request.args.get(
        "delivery_date",
        ""
    ).strip()

    proof_filter = request.args.get(
        "proof",
        ""
    ).strip()

    rejection_reason_filter = request.args.get(
        "rejection_reason",
        ""
    ).strip()

    allowed_statuses = {
        "AWAITING_PAYMENT",
        "PENDING_VERIFICATION",
        "APPROVED",
        "REJECTED"
    }

    if status_filter not in allowed_statuses:
        status_filter = ""

    allowed_proof_filters = {
        "uploaded",
        "reported_elsewhere",
        "not_reported"
    }

    if proof_filter not in allowed_proof_filters:
        proof_filter = ""

    allowed_rejection_reasons = {
        "Payment not received",
        "Invalid payment proof",
        "Customer cancelled",
        "Duplicate order",
        "Production unavailable",
        "Other"
    }

    if (
        rejection_reason_filter
        not in allowed_rejection_reasons
    ):
        rejection_reason_filter = ""

    delivery_date_value = None

    if delivery_date_filter:
        try:
            delivery_date_value = date.fromisoformat(
                delivery_date_filter
            )
        except ValueError:
            delivery_date_filter = ""

    orders_query = db.select(Order)

    if search_text:
        search_pattern = f"%{search_text}%"

        orders_query = orders_query.where(
            or_(
                Order.order_code.ilike(
                    search_pattern
                ),
                Order.customer_name.ilike(
                    search_pattern
                ),
                Order.phone.ilike(
                    search_pattern
                )
            )
        )

    if status_filter:
        orders_query = orders_query.where(
            Order.status == status_filter
        )

    if delivery_date_value is not None:
        orders_query = orders_query.where(
            Order.delivery_date == delivery_date_value
        )

    if proof_filter == "uploaded":
        orders_query = orders_query.where(
            Order.screenshot_path.is_not(None)
        )

    elif proof_filter == "reported_elsewhere":
        orders_query = orders_query.where(
            Order.screenshot_path.is_(None),
            Order.status.in_(
                {
                    "PENDING_VERIFICATION",
                    "APPROVED"
                }
            )
        )

    elif proof_filter == "not_reported":
        orders_query = orders_query.where(
            Order.status == "AWAITING_PAYMENT"
        )

    if rejection_reason_filter:
        orders_query = orders_query.where(
            Order.rejection_reason
            == rejection_reason_filter
        )

    orders_query = orders_query.order_by(
        Order.created_at.desc(),
        Order.id.desc()
    )

    orders = db.session.execute(
        orders_query
    ).scalars().all()

    status_count_rows = db.session.execute(
        db.select(
            Order.status,
            db.func.count(Order.id)
        ).group_by(
            Order.status
        )
    ).all()

    status_counts = {
        status: count
        for status, count in status_count_rows
    }

    dashboard_counts = {
        "all": len(orders),
        "awaiting_payment": status_counts.get(
            "AWAITING_PAYMENT",
            0
        ),
        "pending_verification": status_counts.get(
            "PENDING_VERIFICATION",
            0
        ),
        "approved": status_counts.get(
            "APPROVED",
            0
        ),
        "rejected": status_counts.get(
            "REJECTED",
            0
        )
    }

    minimum_date, maximum_date = get_booking_window()

    ensure_booking_window_capacities(
        minimum_date,
        maximum_date
    )

    capacity_days = get_available_booking_days(
        minimum_date,
        maximum_date
    )

    return render_template(
        "admin_orders.html",
        title="Orders",
        orders=orders,
        capacity_days=capacity_days,
        dashboard_counts=dashboard_counts,
        search_text=search_text,
        status_filter=status_filter,
        delivery_date_filter=delivery_date_filter,
        proof_filter=proof_filter,
        rejection_reason_filter=rejection_reason_filter
    )

@app.route("/admin/capacity")
@login_required
def admin_capacity():
    booking_minimum_date, booking_maximum_date = (
        get_booking_window()
    )

    planning_minimum_date = (
        booking_maximum_date
        + timedelta(days=1)
    )

    planning_maximum_date = (
        date.today()
        + timedelta(days=28)
    )

    ensure_booking_window_capacities(
        booking_minimum_date,
        planning_maximum_date
    )

    booking_window_days = get_available_booking_days(
        booking_minimum_date,
        booking_maximum_date
    )

    planning_days = get_available_booking_days(
        planning_minimum_date,
        planning_maximum_date
    )

    return render_template(
        "admin_capacity.html",
        title="Daily Capacity",
        booking_window_days=booking_window_days,
        planning_days=planning_days
    )

@app.route(
    "/admin/capacity/<production_date>/update",
    methods=["POST"]
)
@login_required
def admin_capacity_update(production_date):
    try:
        production_date_value = date.fromisoformat(
            production_date
        )
    except ValueError:
        flash("Invalid production date.")

        return redirect(
            url_for("admin_capacity")
        )

    day_capacity = db.session.execute(
        db.select(DayCapacity).filter_by(
            production_date=production_date_value
        )
    ).scalar_one_or_none()

    if day_capacity is None:
        flash("Production day not found.")

        return redirect(
            url_for("admin_capacity")
        )

    capacity_text = request.form.get(
        "capacity_total",
        ""
    ).strip()

    activity_value = request.form.get(
        "activity",
        ""
    ).strip()

    try:
        new_capacity = int(capacity_text)
    except ValueError:
        flash(
            "Capacity must be a whole number."
        )

        return redirect(
            url_for("admin_capacity")
        )

    if new_capacity < 0:
        flash(
            "Capacity cannot be negative."
        )

        return redirect(
            url_for("admin_capacity")
        )

    pending_quantity = db.session.execute(
        db.select(
            db.func.coalesce(
                db.func.sum(Order.quantity),
                0
            )
        ).where(
            Order.delivery_date
            == production_date_value,
            Order.status
            == "PENDING_VERIFICATION"
        )
    ).scalar_one()

    committed_quantity = (
        day_capacity.capacity_used
        + pending_quantity
    )

    if new_capacity < committed_quantity:
        flash(
            "Capacity cannot be lower than the "
            f"committed quantity of "
            f"{committed_quantity}."
        )

        return redirect(
            url_for("admin_capacity")
        )

    if activity_value not in {
        "active",
        "inactive"
    }:
        flash("Please select a valid activity state.")

        return redirect(
            url_for("admin_capacity")
        )

    day_capacity.capacity_total = new_capacity
    day_capacity.is_active = (
        activity_value == "active"
    )

    db.session.commit()

    flash(
        f"Capacity for "
        f"{production_date_value.strftime('%d-%m-%Y')} "
        "updated successfully."
    )

    return redirect(
        url_for("admin_capacity")
    )


@app.route("/admin/settings", methods=["GET", "POST"])
@login_required
def admin_settings():
    settings = get_business_settings()

    if request.method == "POST":
        mbway_number = request.form.get(
            "mbway_number",
            ""
        ).strip()

        whatsapp_number = request.form.get(
            "whatsapp_number",
            ""
        ).strip()

        if not mbway_number or not whatsapp_number:
            return render_template(
                "admin_settings.html",
                title="Payment Settings",
                settings=settings,
                error="Please complete both fields.",
                saved=False
            )

        settings.mbway_number = mbway_number
        settings.whatsapp_number = whatsapp_number

        db.session.commit()

        flash("Payment settings saved successfully.")

        return redirect(
            url_for("admin_settings")
        )

    return render_template(
        "admin_settings.html",
        title="Payment Settings",
        settings=settings,
    )


@app.route(
    "/admin/orders/<order_code>/payment-proof"
)
@login_required
def admin_payment_proof(order_code):
    order = db.session.execute(
        db.select(Order).filter_by(
            order_code=order_code
        )
    ).scalar_one_or_none()

    if (
        order is None
        or not order.screenshot_path
    ):
        abort(404)

    proof_path = (
        UPLOAD_FOLDER
        / order.screenshot_path
    )

    if not proof_path.is_file():
        abort(404)

    return send_file(
        proof_path,
        as_attachment=False,
        download_name=(
            order.screenshot_path
        )
    )


@app.route(
    "/admin/orders/<order_code>/action",
    methods=["POST"]
)
@login_required
def admin_order_action(order_code):
    order = db.session.execute(
        db.select(Order).filter_by(
            order_code=order_code
        )
    ).scalar_one_or_none()

    if order is None:
        return _("Order not found."), 404

    action = request.form.get(
        "action",
        ""
    ).strip()

    rejection_reason = request.form.get(
        "rejection_reason",
        ""
    ).strip()

    if action == "mark_payment_reported":
        if order.status != "AWAITING_PAYMENT":
            flash(
                "This order is not awaiting payment."
            )

            return redirect(
                url_for("admin_orders")
            )

        minimum_date, maximum_date = (
            get_booking_window()
        )

        available_days = (
            get_available_booking_days(
                minimum_date,
                maximum_date
            )
        )

        selected_day = next(
            (
                day
                for day in available_days
                if day["date_value"]
                == order.delivery_date.isoformat()
            ),
            None
        )

        if selected_day is None:
            flash(
                "Warning: this order date is outside "
                "the current booking window."
            )

        elif (
            order.quantity
            > selected_day["remaining_capacity"]
        ):
            shortage = (
                order.quantity
                - selected_day["remaining_capacity"]
            )

            flash(
                f"Warning: order {order.order_code} "
                f"exceeds remaining capacity by "
                f"{shortage} dishes. Payment was "
                "still marked as reported."
            )

        order.status = "PENDING_VERIFICATION"

        db.session.commit()

        flash(
            f"Payment reported for order "
            f"{order.order_code}."
        )

    elif action == "undo_payment_reported":
        if order.status != "PENDING_VERIFICATION":
            flash(
                "Only orders pending verification "
                "can be returned to awaiting payment."
            )

            return redirect(
                url_for("admin_orders")
            )

        if order.screenshot_path:
            flash(
                "This action is unavailable because "
                "a payment proof was uploaded."
            )

            return redirect(
                url_for("admin_orders")
            )

        order.status = "AWAITING_PAYMENT"

        db.session.commit()

        flash(
            f"Payment report was undone for order "
            f"{order.order_code}."
        )

    elif action == "undo_approval":
        if order.status != "APPROVED":
            flash(
                "Only approved orders can have "
                "their approval undone."
            )

            return redirect(
                url_for(
                    "admin_orders",
                    _anchor="orders-heading"
                )
            )

        day_capacity = db.session.execute(
            db.select(DayCapacity).filter_by(
                production_date=order.delivery_date
            )
        ).scalar_one_or_none()

        if day_capacity is None:
            flash(
                "No capacity record exists for this "
                "production date."
            )

            return redirect(
                url_for(
                    "admin_orders",
                    _anchor="orders-heading"
                )
            )

        day_capacity.capacity_used = max(
            day_capacity.capacity_used
            - order.quantity,
            0
        )

        order.status = "PENDING_VERIFICATION"
        order.approved_at = None

        db.session.commit()

        flash(
            f"Approval was undone for order "
            f"{order.order_code}."
        )


    elif action == "reopen_pending":
        if order.status != "REJECTED":
            flash(
                "Only rejected orders can be "
                "reopened."
            )

            return redirect(
                url_for(
                    "admin_orders",
                    _anchor="orders-heading"
                )
            )

        order.status = "PENDING_VERIFICATION"
        order.rejected_at = None
        order.rejection_reason = None

        db.session.commit()

        flash(
            f"Order {order.order_code} was reopened "
            "for payment verification."
        )


    elif action == "reopen_awaiting_payment":
        if order.status != "REJECTED":
            flash(
                "Only rejected orders can be "
                "reopened."
            )

            return redirect(
                url_for(
                    "admin_orders",
                    _anchor="orders-heading"
                )
            )

        order.status = "AWAITING_PAYMENT"
        order.rejected_at = None
        order.rejection_reason = None

        db.session.commit()

        flash(
            f"Order {order.order_code} was reopened "
            "and is awaiting payment."
        )

    elif action == "approve":
        if order.status != "PENDING_VERIFICATION":
            flash(
                "Only orders pending verification "
                "can be approved."
            )

            return redirect(
                url_for("admin_orders")
            )

        day_capacity = db.session.execute(
            db.select(DayCapacity).filter_by(
                production_date=order.delivery_date
            )
        ).scalar_one_or_none()

        if day_capacity is None:
            flash(
                "No capacity record exists for this "
                "production date."
            )

            return redirect(
                url_for("admin_orders")
            )

        current_available_capacity = (
            day_capacity.capacity_total
            - day_capacity.capacity_used
        )

        if order.quantity > current_available_capacity:
            shortage = (
                order.quantity
                - current_available_capacity
            )

            flash(
                f"Warning: approving order "
                f"{order.order_code} exceeds total "
                f"production capacity by {shortage} dishes."
            )

        day_capacity.capacity_used += order.quantity
        order.status = "APPROVED"
        order.approved_at = datetime.now(timezone.utc)

        db.session.commit()

        flash(
            f"Order {order.order_code} approved."
        )


    elif action == "reject":
        if order.status not in {
            "AWAITING_PAYMENT",
            "PENDING_VERIFICATION"
        }:
            flash(
                "Only open orders can be rejected."
            )

            return redirect(
                url_for("admin_orders")
            )

        if not rejection_reason:
            flash(
                "Please select a rejection reason."
            )

            return redirect(
                url_for("admin_orders")
            )

        order.status = "REJECTED"
        order.rejected_at = datetime.now(timezone.utc)
        order.rejection_reason = rejection_reason

        db.session.commit()

        flash(
            f"Order {order.order_code} rejected because {rejection_reason}."
        )

    else:
        flash(
            "Please select a valid order action."
        )

    return redirect(
        url_for(
            "admin_orders",
            _anchor="orders-heading"
        )
    )


@app.route("/admin/bake-plan")
@login_required
def admin_bake_plan():
    today = date.today()
    final_date = today + timedelta(days=14)

    approved_orders = db.session.execute(
        db.select(Order)
        .where(
            Order.status == "APPROVED",
            Order.delivery_date >= today,
            Order.delivery_date <= final_date
        )
        .order_by(
            Order.delivery_date.asc(),
            Order.id.asc()
        )
    ).scalars().all()

    totals_by_date = {}

    for order in approved_orders:
        production_date = order.delivery_date

        if production_date not in totals_by_date:
            totals_by_date[production_date] = {
                "order_count": 0,
                "walnut_quantity": 0,
                "mixed_quantity": 0,
                "pistachio_quantity": 0,
                "total_quantity": 0
            }

        day_totals = totals_by_date[
            production_date
        ]

        day_totals["order_count"] += 1

        day_totals["walnut_quantity"] += (
            order.walnut_quantity or 0
        )

        day_totals["mixed_quantity"] += (
            order.mixed_quantity or 0
        )

        day_totals["pistachio_quantity"] += (
            order.pistachio_quantity or 0
        )

        day_totals["total_quantity"] += (
            order.quantity or 0
        )

    bake_plan_days = []

    current_date = today

    while current_date <= final_date:
        totals = totals_by_date.get(
            current_date,
            {
                "order_count": 0,
                "walnut_quantity": 0,
                "mixed_quantity": 0,
                "pistachio_quantity": 0,
                "total_quantity": 0
            }
        )

        bake_plan_days.append(
            {
                "production_date": current_date,
                "weekday": current_date.strftime(
                    "%A"
                ),
                "date_display": (
                    current_date.strftime(
                        "%d-%m-%Y"
                    )
                ),
                "is_today": (
                    current_date == today
                ),
                "order_count": totals[
                    "order_count"
                ],
                "walnut_quantity": totals[
                    "walnut_quantity"
                ],
                "mixed_quantity": totals[
                    "mixed_quantity"
                ],
                "pistachio_quantity": totals[
                    "pistachio_quantity"
                ],
                "total_quantity": totals[
                    "total_quantity"
                ]
            }
        )

        current_date += timedelta(days=1)

    today_plan = bake_plan_days[0]

    today_orders = [
        order
        for order in approved_orders
        if order.delivery_date == today
    ]

    period_totals = {
        "order_count": sum(
            day["order_count"]
            for day in bake_plan_days
        ),
        "walnut_quantity": sum(
            day["walnut_quantity"]
            for day in bake_plan_days
        ),
        "mixed_quantity": sum(
            day["mixed_quantity"]
            for day in bake_plan_days
        ),
        "pistachio_quantity": sum(
            day["pistachio_quantity"]
            for day in bake_plan_days
        ),
        "total_quantity": sum(
            day["total_quantity"]
            for day in bake_plan_days
        )
    }

    return render_template(
        "admin_bake_plan.html",
        title="Bake Plan",
        bake_plan_days=bake_plan_days,
        today_plan=today_plan,
        today_orders=today_orders,
        period_totals=period_totals
    )


# Start the development server
if __name__ == "__main__":
    app.run()
