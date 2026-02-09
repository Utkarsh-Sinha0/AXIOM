"""
Utility helpers for validation, formatting, and lightweight calculations.
"""

from __future__ import annotations

import json
import math
import random
import re
import string
from datetime import datetime, timedelta
from typing import Any, Dict, List


def validate_coordinates(lat: float, lon: float) -> bool:
    return -90 <= lat <= 90 and -180 <= lon <= 180


def validate_radius(radius_m: int) -> bool:
    return 50 <= radius_m <= 1500


def validate_email(email: str) -> bool:
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return re.match(pattern, email) is not None


def format_duration_seconds(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        minutes = seconds // 60
        return f"{minutes}m"
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours}h {minutes}m" if minutes > 0 else f"{hours}h"


def format_file_size_bytes(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes:.1f} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"


def format_currency_inr(amount: float) -> str:
    return f"\u20b9{amount:,.2f}"


def format_percentage(value: float, decimal_places: int = 1) -> str:
    return f"{value:.{decimal_places}f}%"


def format_phone_indian(number: str) -> str:
    digits = "".join(filter(str.isdigit, number))
    if len(digits) == 10:
        return f"+91 {digits[:5]} {digits[5:]}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits[:2]} {digits[2:7]} {digits[7:]}"
    return number


def iso_to_datetime(iso_string: str) -> datetime:
    return datetime.fromisoformat(iso_string.replace("Z", "+00:00"))


def datetime_to_iso(dt: datetime) -> str:
    return dt.isoformat()


def format_datetime_relative(dt: datetime, now: datetime | None = None) -> str:
    now = now or datetime.now()
    diff = now - dt

    if diff.days > 0:
        return f"{diff.days} days ago"
    if diff.seconds > 3600:
        hours = diff.seconds // 3600
        return f"{hours} hours ago"
    if diff.seconds > 60:
        minutes = diff.seconds // 60
        return f"{minutes} minutes ago"
    return "Just now"


def add_business_days(start_date: datetime, days: int) -> datetime:
    result = start_date
    added_days = 0

    while added_days < days:
        result += timedelta(days=1)
        if result.weekday() < 5:
            added_days += 1

    return result


def is_weekend(dt: datetime) -> bool:
    return dt.weekday() >= 5


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def truncate_string(text: str, max_length: int, suffix: str = "...") -> str:
    if len(text) <= max_length:
        return text
    if max_length <= len(suffix):
        return suffix[:max_length]
    trimmed = text[: max_length - len(suffix)].rstrip()
    if not trimmed:
        return suffix[:max_length]
    return trimmed + suffix


def generate_random_string(length: int) -> str:
    return "".join(random.choices(string.ascii_letters + string.digits, k=length))


def extract_numbers(text: str) -> List[int]:
    return [int(num) for num in re.findall(r"\d+", text)]


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return radius_km * c


def percentage_change(old_value: float, new_value: float) -> float:
    if old_value == 0:
        return 0 if new_value == 0 else float("inf")
    return ((new_value - old_value) / old_value) * 100


def round_to_nearest(value: float, multiple: int) -> int:
    if multiple == 0:
        raise ValueError("multiple must be non-zero")
    quotient = value / multiple
    if quotient >= 0:
        return int(math.floor(quotient + 0.5) * multiple)
    return int(math.ceil(quotient - 0.5) * multiple)


def compound_interest(principal: float, rate: float, time: int, n: int = 1) -> float:
    return principal * (1 + rate / (100 * n)) ** (n * time)


def safe_json_loads(json_string: str) -> Dict[str, Any]:
    try:
        return json.loads(json_string)
    except json.JSONDecodeError:
        return {}


def safe_json_dumps(obj: Any) -> str:
    try:
        return json.dumps(obj)
    except (TypeError, ValueError):
        return "{}"


def flatten_json(data: Dict[str, Any], parent_key: str = "", sep: str = ".") -> Dict[str, Any]:
    items: list[tuple[str, Any]] = []
    for key, value in data.items():
        new_key = f"{parent_key}{sep}{key}" if parent_key else key
        if isinstance(value, dict):
            items.extend(flatten_json(value, new_key, sep=sep).items())
        else:
            items.append((new_key, value))
    return dict(items)


def deep_get(data: Dict[str, Any], key_path: str, default: Any = None) -> Any:
    keys = key_path.split(".")
    current: Any = data
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default
    return current
