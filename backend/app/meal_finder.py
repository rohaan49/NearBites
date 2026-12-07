"""Database-grounded meal discovery from short English, Urdu and Roman Urdu requests.

This is an explainable parser and ranking rule, not an LLM or a calibrated score.
"""

import os
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .database import get_db
from .delivery import distance_km
from .models import Address, Dish, Kitchen, Order, OrderItem, Review, User
from .security import bearer, decode_token


router = APIRouter()
Db = Annotated[Session, Depends(get_db)]
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]

DISH_TERMS: dict[str, tuple[str, ...]] = {
    "biryani": ("biryani", "biriyani", "بریانی"),
    "karahi": ("karahi", "karai", "کڑاہی", "کراہی"),
    "nihari": ("nihari", "نہاری"),
    "haleem": ("haleem", "halim", "حلیم"),
    "daal": ("daal", "dal", "دال"),
    "chawal": ("chawal", "rice", "چاول"),
    "halwa puri": ("halwa puri", "halwa poori", "halwapuri", "حلوہ پوری"),
    "paratha": ("paratha", "پراٹھا"),
    "pulao": ("pulao", "pilau", "پلاؤ"),
    "samosa": ("samosa", "سموسہ"),
    "roti": ("roti", "chapati", "روٹی", "چپاتی"),
}
STOP_WORDS = {"i", "want", "me", "the", "a", "an", "am", "best", "good", "top", "food", "meal", "dish", "in", "town", "from", "near", "nearby", "tonight", "today", "tomorrow", "now", "under", "below", "less", "than", "up", "to", "rs", "pkr", "rupees", "max", "maximum", "upto", "price", "budget", "extra", "leftover", "leftovers", "surplus", "portion", "portions", "available", "please", "hungry", "something", "show", "find", "recommend", "suggest", "popular", "dinner", "lunch", "breakfast", "friday", "saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "for", "mujhe", "chahiye", "koi", "kuch", "acha", "achi", "sab", "se", "ka", "ki", "ke", "mein", "mai", "aur", "mere", "pass", "paas", "wala", "wali", "khana", "khane", "کل", "آج", "مجھے", "چاہیے", "کھانا", "بہترین", "قریب", "روپے", "سے", "کم", "تک"}


def _contains(text: str, term: str) -> bool:
    # ASCII words need boundaries; Urdu terms can be adjacent to Urdu particles.
    if term.isascii():
        return re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])", text) is not None
    return term in text


def parse_request(query: str, area: str | None = None) -> dict:
    text = " ".join(query.lower().strip().split())
    dishes = [name for name, variants in DISH_TERMS.items() if any(_contains(text, variant) for variant in variants)]
    sector = re.search(r"\b([a-zA-Z])\s*[-–]?\s*(\d{1,2})(?:\s*/\s*(\d{1,2}))?\b", text)
    sector_area = f"{sector.group(1).upper()}-{sector.group(2)}" + (f"/{sector.group(3)}" if sector and sector.group(3) else "") if sector else None
    parsed_area = area.strip() if area and area.strip() else sector_area
    money = re.search(r"(?:under|below|less than|up to|upto|max(?:imum)?|rs\.?|pkr|روپے|سے کم|تک)\s*(\d{2,5})\b", text)
    if money is None:
        money = re.search(r"\b(\d{2,5})\s*(?:rs|rupees|pkr|روپے)\b", text)
    max_price = int(money.group(1)) if money else None
    surplus = any(_contains(text, word) for word in ("surplus", "extra portions", "leftover", "leftovers", "bachi hui", "bacha hua", "bachay huay", "اضافی", "بچا ہوا", "بچی ہوئی"))
    near_me = any(_contains(text, word) for word in ("near me", "nearby", "mere paas", "meray paas", "میرے قریب", "قریب"))
    future = any(_contains(text, word) for word in ("tonight", "later", "tomorrow", "kal", "آج رات", "کل"))
    unsupported_diet = any(_contains(text, word) for word in ("vegetarian", "vegan", "halal certified", "gluten free", "allergy safe", "allergic", "allergy", "nut free", "dairy free", "allergen free", "peanut free", "celiac", "الرجی"))
    stripped = text
    for variants in DISH_TERMS.values():
        for variant in variants:
            stripped = stripped.replace(variant, " ")
    if sector:
        stripped = stripped.replace(sector.group(0), " ")
    keywords = [token for token in re.findall(r"[a-z]+|[\u0600-\u06ff]+", stripped) if token not in STOP_WORDS and len(token) > 2]
    return {"dishes": dishes, "max_price_pkr": max_price, "area": parsed_area,
            "surplus_only": surplus, "near_me": near_me, "future_requested": future,
            "unsupported_dietary_request": unsupported_diet, "keywords": keywords}


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _fresh_photo(dish: Dish, now: datetime) -> bool:
    return not dish.photo_policy_required or (dish.photo_captured_at is not None and timedelta(0) <= now - _utc(dish.photo_captured_at) <= timedelta(hours=24))


def _dish_card(dish: Dish, kitchen: Kitchen, distance: float | None, now: datetime) -> dict:
    return {
        "id": dish.id, "vendor_id": kitchen.id, "vendor_name": kitchen.name,
        "area": kitchen.area, "distance_km": round(distance, 1) if distance is not None else None,
        "name": dish.name, "description": dish.description, "price_pkr": dish.price_pkr,
        "portion_size": dish.portion_size, "image_url": dish.image_url,
        "portions_available": dish.portions_available, "portions_total": dish.portions_total,
        "photo_policy_required": dish.photo_policy_required, "fresh_photo": _fresh_photo(dish, now),
        "is_surplus": dish.is_surplus, "prepared_at": dish.prepared_at,
        "order_by": dish.order_by, "orderable_now": True, "tag": dish.tag,
        "status": dish.status, "is_sample": False,
        "is_demo": kitchen.owner.email.endswith("@demo.nearbites.invalid"),
    }


def find_meals(db: Session, query: str, area: str | None = None, buyer: User | None = None, limit: int = 6) -> dict:
    filters = parse_request(query, area)
    if filters["unsupported_dietary_request"]:
        return {"items": [], "filters": filters, "message": "dietary_not_verified", "total_matches": 0}
    address = db.scalar(select(Address).where(Address.user_id == buyer.id).order_by(Address.is_default.desc()).limit(1)) if buyer else None
    has_location = bool(address and address.latitude is not None and address.longitude is not None)
    if filters["near_me"] and not has_location and not filters["area"]:
        return {"items": [], "filters": filters, "message": "need_location", "total_matches": 0}
    now = datetime.now(timezone.utc)
    candidate_stmt = select(Dish, Kitchen).join(Kitchen, Kitchen.id == Dish.kitchen_id).where(
        Dish.status == "approved", Dish.portions_available > 0,
        or_(Dish.is_surplus.is_(False), Dish.order_by > now),
        Kitchen.status == "active", Kitchen.training_verified.is_(True),
        Kitchen.latitude.is_not(None), Kitchen.longitude.is_not(None),
    )
    if filters["surplus_only"]:
        candidate_stmt = candidate_stmt.where(Dish.is_surplus.is_(True))
    if filters["max_price_pkr"] is not None:
        candidate_stmt = candidate_stmt.where(Dish.price_pkr <= filters["max_price_pkr"])
    if filters["area"]:
        candidate_stmt = candidate_stmt.where(Kitchen.area.ilike(f"%{filters['area']}%"))
    candidates = db.execute(candidate_stmt).all()
    if not candidates:
        return {"items": [], "filters": filters, "message": "no_matches", "total_matches": 0}
    since = now - timedelta(days=30)
    sold = Counter(dict(db.execute(select(OrderItem.dish_id, func.sum(OrderItem.quantity)).join(Order, Order.id == OrderItem.order_id).where(
        Order.status == "delivered", Order.placed_at >= since,
        OrderItem.dish_id.in_([dish.id for dish, _ in candidates]),
    ).group_by(OrderItem.dish_id)).all()))
    own = Counter(dict(db.execute(select(OrderItem.dish_id, func.sum(OrderItem.quantity)).join(Order, Order.id == OrderItem.order_id).where(
        Order.buyer_id == buyer.id, Order.status == "delivered",
        OrderItem.dish_id.in_([dish.id for dish, _ in candidates]),
    ).group_by(OrderItem.dish_id)).all())) if buyer else Counter()
    rating_rows = db.execute(select(Review.kitchen_id, func.count(Review.id), func.sum(Review.rating), User.email)
        .join(Kitchen, Kitchen.id == Review.kitchen_id).join(User, User.id == Kitchen.owner_id)
        .group_by(Review.kitchen_id, User.email)).all()
    ratings = {kitchen_id: (int(count), float(total)) for kitchen_id, count, total, _ in rating_rows}
    cohort = {False: [0, 0.0], True: [0, 0.0]}
    for _, count, total, owner_email in rating_rows:
        group = cohort[owner_email.endswith("@demo.nearbites.invalid")]
        group[0] += int(count)
        group[1] += float(total)
    ranked = []
    max_delivery = float(os.getenv("MAX_DELIVERY_KM", "10"))
    for dish, kitchen in candidates:
        if not _fresh_photo(dish, now):
            continue
        if filters["surplus_only"] and not dish.is_surplus:
            continue
        if filters["max_price_pkr"] is not None and dish.price_pkr > filters["max_price_pkr"]:
            continue
        if filters["area"] and filters["area"].lower() not in kitchen.area.lower():
            continue
        normalized = f"{dish.name} {dish.description} {kitchen.name}".lower()
        if filters["dishes"] and not all(any(_contains(normalized, variant) for variant in DISH_TERMS[name]) for name in filters["dishes"]):
            continue
        if filters["keywords"] and not all(_contains(normalized, word) for word in filters["keywords"]):
            continue
        distance = distance_km(address.latitude, address.longitude, kitchen.latitude, kitchen.longitude) if has_location else None
        if distance is not None and distance > max_delivery:
            continue
        count, total = ratings.get(kitchen.id, (0, 0.0))
        cohort_count, cohort_total = cohort[kitchen.owner.email.endswith("@demo.nearbites.invalid")]
        prior = cohort_total / cohort_count if cohort_count else 3.5
        adjusted = (total + 5 * prior) / (count + 5) if count else None
        portions_sold = int(sold[dish.id])
        # Text and hard availability filters decide eligibility; these values order eligible results.
        score = (adjusted or 0) * 10 + min(portions_sold, 20) + (max(0, max_delivery - distance) if distance is not None else 0)
        score += min(12, own[dish.id] * 3)
        score += 2 if dish.is_surplus and filters["surplus_only"] else 0
        if dish.is_surplus and dish.order_by and _utc(dish.order_by) <= now + timedelta(hours=3):
            score += 3
        evidence = {"distance_km": round(distance, 1) if distance is not None else None,
                    "portions_sold_30d": portions_sold, "kitchen_rating": round(adjusted, 1) if adjusted is not None else None,
                    "kitchen_review_count": count, "previously_ordered": own[dish.id] > 0,
                    "is_demo": kitchen.owner.email.endswith("@demo.nearbites.invalid")}
        ranked.append((score, portions_sold, dish.id, {"dish": _dish_card(dish, kitchen, distance, now), "evidence": evidence}))
    ranked.sort(key=lambda row: (-row[0], -row[1], row[2]))
    return {"items": [row[3] for row in ranked[:limit]], "filters": filters,
            "message": "matches" if ranked else "no_matches", "total_matches": len(ranked)}


@router.get("/meal-finder")
def meal_finder(db: Db, credentials: Credentials, q: str = Query(min_length=2, max_length=200),
                area: str | None = Query(None, max_length=80)) -> dict:
    buyer = None
    if credentials is not None:
        claims = decode_token(credentials.credentials, "access")
        buyer = db.get(User, claims["sub"])
    return find_meals(db, q, area, buyer)
