import re
from datetime import date


def validate_order_fields(
    customer_name,
    phone,
    walnut_quantity,
    mixed_quantity,
    pistachio_quantity,
    delivery_date,
    minimum_date,
    maximum_date,
    available_days
):
    customer_name = customer_name.strip()
    phone = phone.strip()
    delivery_date = delivery_date.strip()
    walnut_quantity = walnut_quantity.strip()
    mixed_quantity = mixed_quantity.strip()
    pistachio_quantity = pistachio_quantity.strip()

    if (
        not customer_name
        or not phone
        or not delivery_date
        or not walnut_quantity
        or not mixed_quantity
        or not pistachio_quantity
    ):
        return None, "Please complete all fields."

    if len(customer_name) < 2:
        return (
            None,
            "Please enter a name with at least 2 characters."
        )

    if not re.fullmatch(
        r"[0-9+()\-\s]+",
        phone
    ):
        return None, "Please enter a valid phone number."

    phone_digits = re.sub(
        r"\D",
        "",
        phone
    )

    if len(phone_digits) < 7 or len(phone_digits) > 15:
        return (
            None,
            "The phone number must contain between "
            "7 and 15 digits."
        )

    try:
        delivery_date_value = date.fromisoformat(
            delivery_date
        )
    except ValueError:
        return None, "Please select a valid production date."

    if (
        delivery_date_value < minimum_date
        or delivery_date_value > maximum_date
    ):
        return (
            None,
            "Please select a production date within "
            "the available booking period."
        )

    selected_day = next(
        (
            day
            for day in available_days
            if day["date_value"] == delivery_date
        ),
        None
    )

    if selected_day is None:
        return (
            None,
            "Please select an available production date."
        )

    try:
        walnut_quantity_number = int(walnut_quantity)

        mixed_quantity_number = int(mixed_quantity)

        pistachio_quantity_number = int(pistachio_quantity)

    except ValueError:
        return (
            None,
            "Baklava quantities must be whole numbers."
        )

    product_quantities = {
        "walnut": walnut_quantity_number,
        "mixed": mixed_quantity_number,
        "pistachio": pistachio_quantity_number
    }

    if any(
        quantity_value < 0
        for quantity_value
        in product_quantities.values()
    ):
        return (
            None,
            "Baklava quantities cannot be negative."
        )

    quantity_number = sum(
        product_quantities.values()
    )

    if quantity_number < 1:
        return (
            None,
            "Please select at least one baklava dish."
        )

    if not selected_day["is_active"]:
        return (
            None,
            "The selected production date is not active."
        )

    if selected_day["sold_out"]:
        return (
            None,
            "The selected production date is sold out."
        )

    if quantity_number > selected_day["remaining_capacity"]:
        return (
            None,
            "Only "
            f"{selected_day['remaining_capacity']} "
            "baklava dishes are available for the selected date."
        )

    validated_data = {
        "customer_name": customer_name,
        "phone": phone,
        "delivery_date": delivery_date,
        "delivery_date_value": delivery_date_value,
        "walnut_quantity": walnut_quantity,
        "walnut_quantity_number": (walnut_quantity_number),
        "mixed_quantity": mixed_quantity,        
        "mixed_quantity_number": (mixed_quantity_number),
        "pistachio_quantity": pistachio_quantity,
        "pistachio_quantity_number": (pistachio_quantity_number),
        "quantity_number": quantity_number,
        "selected_day": selected_day
    }

    return validated_data, None