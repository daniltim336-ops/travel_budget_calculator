from __future__ import annotations


def validate_required(value: str | None, field_name: str) -> str | None:
    if value is None or not value.strip():
        return f"Поле «{field_name}» обязательно для заполнения."
    return None


def validate_positive_number(value: str | None, field_name: str) -> str | None:
    try:
        number = float(value or "")
    except ValueError:
        return f"Поле «{field_name}» должно быть числом."
    if number <= 0:
        return f"Поле «{field_name}» должно быть больше нуля."
    return None


def validate_non_negative_number(value: str | None, field_name: str) -> str | None:
    try:
        number = float(value or "")
    except ValueError:
        return f"Поле «{field_name}» должно быть числом."
    if number < 0:
        return f"Поле «{field_name}» не может быть отрицательным."
    return None


def collect_trip_errors(form) -> list[str]:
    errors = []
    for field, label in [("title", "Название"), ("place", "Место")]:
        error = validate_required(form.get(field), label)
        if error:
            errors.append(error)
    budget_error = validate_non_negative_number(form.get("budget"), "Бюджет")
    if budget_error:
        errors.append(budget_error)
    return errors


def collect_expense_errors(form) -> list[str]:
    errors = []
    for field, label in [("category", "Категория"), ("description", "Описание")]:
        error = validate_required(form.get(field), label)
        if error:
            errors.append(error)
    amount_error = validate_positive_number(form.get("amount"), "Сумма")
    if amount_error:
        errors.append(amount_error)
    return errors
