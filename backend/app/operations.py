from datetime import datetime, timedelta, timezone
from collections import Counter, defaultdict
from hashlib import sha256
import os
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy import Float, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import (
    Address,
    AdminSetting,
    Dish,
    HygieneReport,
    Kitchen,
    KitchenVisit,
    ModerationEvent,
    Order,
    OrderItem,
    OrderStatusEvent,
    Review,
    User,
)
from .security import bearer, current_user, decode_token, require_admin
from .email import notify
from .delivery import distance_km


router = APIRouter()
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]
Admin = Annotated[User, Depends(require_admin)]


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


class KitchenVisitIn(BaseModel):
    session_id: UUID


class ReportIn(BaseModel):
    description: str = Field(min_length=10, max_length=2000)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class AdminStatusIn(BaseModel):
    status: Literal["cancelled"]


class OrderCorrectionIn(BaseModel):
    correction: Literal["cash_not_received", "not_delivered"]
    reason: str = Field(min_length=5, max_length=500)


class ReportDecisionIn(BaseModel):
    status: Literal["resolved", "dismissed"]
    reason: str = Field(min_length=5, max_length=500)


class SettingsIn(BaseModel):
    hygiene_flag_threshold: int = Field(ge=1, le=20)
    review_sla_hours: int = Field(ge=1, le=168)
    notifications_enabled: bool


def range_start(value: str) -> datetime:
    days = {"today": 1, "week": 7, "month": 30}.get(value)
    if days is None:
        raise HTTPException(422, "Range must be today, week, or month")
    return datetime.now(timezone.utc) - timedelta(days=days)


def kitchen_for(db: Session, user: User) -> Kitchen:
    kitchen = db.scalar(select(Kitchen).where(Kitchen.owner_id == user.id))
    if kitchen is None:
        raise HTTPException(404, "Kitchen not found")
    return kitchen


def order_for_buyer(db: Session, order_id: str, user: User) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.buyer_id != user.id:
        raise HTTPException(404, "Order not found")
    return order


def reviewer_label(name: str) -> str:
    parts = name.strip().split()
    return f"{parts[0]} {parts[-1][0]}." if len(parts) > 1 else (parts[0] if parts else "Customer")


def review_out(row: Review, buyer_name: str | None = None) -> dict:
    return {
        "id": row.id,
        "order_id": row.order_id,
        "rating": row.rating,
        "comment": row.comment,
        "created_at": row.created_at,
        "reviewer_name": reviewer_label(buyer_name) if buyer_name else "Customer",
    }


@router.post("/orders/{order_id}/review", status_code=201)
def create_review(order_id: str, payload: ReviewIn, user: CurrentUser, db: Db) -> dict:
    order = order_for_buyer(db, order_id, user)
    if order.status != "delivered":
        raise HTTPException(409, "Only delivered orders can be reviewed")
    row = Review(
        order_id=order.id,
        buyer_id=user.id,
        kitchen_id=order.kitchen_id,
        **payload.model_dump(),
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Order already reviewed") from exc
    db.refresh(row)
    return review_out(row, user.name)


@router.post("/vendors/{vendor_id}/visit")
def record_kitchen_visit(
    vendor_id: str, payload: KitchenVisitIn, db: Db,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> dict:
    kitchen = db.get(Kitchen, vendor_id)
    if kitchen is None or kitchen.status not in {"active", "sample"}:
        raise HTTPException(404, "Vendor not found")
    buyer = None
    if credentials is not None:
        claims = decode_token(credentials.credentials, "access")
        buyer = db.get(User, claims["sub"])
    if buyer is not None and buyer.id == kitchen.owner_id:
        return {"recorded": False}
    now = datetime.now(timezone.utc)
    key = sha256(f"{os.environ['JWT_SECRET']}:{payload.session_id}".encode()).hexdigest()
    existing = db.scalar(select(KitchenVisit).where(
        KitchenVisit.kitchen_id == kitchen.id, KitchenVisit.visitor_key == key,
        KitchenVisit.visit_day == now.date(),
    ))
    if existing is not None:
        if buyer is not None and existing.buyer_id is None:
            existing.buyer_id = buyer.id
            db.commit()
        return {"recorded": False}
    db.add(KitchenVisit(
        kitchen_id=kitchen.id, buyer_id=buyer.id if buyer else None,
        visitor_key=key, visit_day=now.date(), visited_at=now,
        is_demo=kitchen.status == "sample" or kitchen.owner.email.endswith("@demo.nearbites.invalid") or bool(buyer and buyer.email.endswith("@demo.nearbites.invalid")),
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"recorded": False}
    return {"recorded": True}


@router.get("/vendors/{vendor_id}/reviews")
def vendor_reviews(vendor_id: str, db: Db, limit: int = Query(20, ge=1, le=100)) -> dict:
    kitchen = db.get(Kitchen, vendor_id)
    if kitchen is None or kitchen.status not in {"active", "sample"}:
        raise HTTPException(404, "Vendor not found")
    rows = db.scalars(
        select(Review)
        .where(Review.kitchen_id == vendor_id)
        .order_by(Review.created_at.desc())
        .limit(limit)
    ).all()
    rating = db.scalar(select(func.avg(cast(Review.rating, Float))).where(Review.kitchen_id == vendor_id))
    buyers = dict(db.execute(select(User.id, User.name).where(User.id.in_([r.buyer_id for r in rows]))).all()) if rows else {}
    return {"rating": round(float(rating), 1) if rating is not None else None, "items": [review_out(r, buyers.get(r.buyer_id)) for r in rows]}


@router.post("/orders/{order_id}/hygiene-reports", status_code=201)
def report_hygiene(order_id: str, payload: ReportIn, user: CurrentUser, db: Db) -> dict:
    order = order_for_buyer(db, order_id, user)
    if order.status not in {"accepted", "cooking", "ready", "out_for_delivery", "delivered"}:
        raise HTTPException(409, "The order has not been prepared")
    row = HygieneReport(
        order_id=order.id,
        buyer_id=user.id,
        kitchen_id=order.kitchen_id,
        description=payload.description,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A report already exists for this order") from exc
    db.refresh(row)
    return {"id": row.id, "status": row.status}


@router.get("/seller/dashboard")
def seller_dashboard(user: CurrentUser, db: Db, range: str = "week") -> dict:
    kitchen = kitchen_for(db, user)
    since = range_start(range)
    orders = db.scalars(
        select(Order).where(Order.kitchen_id == kitchen.id, Order.placed_at >= since)
    ).all()
    delivered = [o for o in orders if o.status == "delivered"]
    rating = db.scalar(select(func.avg(cast(Review.rating, Float))).where(Review.kitchen_id == kitchen.id))
    counts = db.execute(
        select(OrderItem.dish_id, OrderItem.name, func.sum(OrderItem.quantity))
        .join(Order)
        .where(Order.kitchen_id == kitchen.id, Order.status == "delivered", Order.placed_at >= since)
        .group_by(OrderItem.dish_id, OrderItem.name)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
    ).all()
    daily = db.execute(
        select(func.date(Order.placed_at), func.count(Order.id))
        .where(Order.kitchen_id == kitchen.id, Order.placed_at >= since)
        .group_by(func.date(Order.placed_at))
        .order_by(func.date(Order.placed_at))
    ).all()
    return {
        "kitchen_id": kitchen.id,
        "training_verified": kitchen.training_verified,
        "orders": len(orders),
        "delivered_orders": len(delivered),
        "revenue_pkr": sum(o.subtotal_pkr for o in delivered if o.payment_status == "paid"),
        "rating": round(float(rating), 1) if rating is not None else None,
        "top_dishes": [{"dish_id": dish_id, "name": name, "quantity": int(qty)} for dish_id, name, qty in counts],
        "orders_by_day": [{"day": day, "orders": count} for day, count in daily],
    }


@router.get("/seller/review-insights")
def seller_review_insights(user: CurrentUser, db: Db) -> dict:
    kitchen = kitchen_for(db, user)
    rows = db.scalars(
        select(Review)
        .where(Review.kitchen_id == kitchen.id)
        .order_by(Review.created_at.desc())
        .limit(50)
    ).all()
    buyers = dict(db.execute(select(User.id, User.name).where(User.id.in_([r.buyer_id for r in rows]))).all()) if rows else {}
    return {
        "total_reviews": db.scalar(
            select(func.count()).select_from(Review).where(Review.kitchen_id == kitchen.id)
        ) or 0,
        "average_rating": db.scalar(
            select(func.avg(cast(Review.rating, Float))).where(Review.kitchen_id == kitchen.id)
        ),
        "recent": [review_out(r, buyers.get(r.buyer_id)) for r in rows],
    }


@router.get("/users/me/recommendations")
def recommendations(user: CurrentUser, db: Db, limit: int = Query(3, ge=1, le=20)) -> dict:
    # Item association from delivered buyer histories; availability and delivery radius are hard filters.
    history = db.execute(select(Order.buyer_id, Order.kitchen_id, OrderItem.dish_id, OrderItem.quantity, Order.placed_at)
        .join(OrderItem, OrderItem.order_id == Order.id).where(Order.status == "delivered")).all()
    own = Counter()
    familiar = Counter()
    buyers: dict[str, set[str]] = defaultdict(set)
    recent_sales = Counter()
    since = datetime.now(timezone.utc) - timedelta(days=90)
    for buyer_id, kitchen_id, dish_id, quantity, placed_at in history:
        buyers[buyer_id].add(dish_id)
        if buyer_id == user.id:
            own[dish_id] += quantity
            familiar[kitchen_id] += 1
        if placed_at.replace(tzinfo=timezone.utc) >= since:
            recent_sales[dish_id] += quantity
    related = Counter()
    if own:
        for basket in buyers.values():
            overlap = len(basket & own.keys())
            if overlap:
                for dish_id in basket - own.keys():
                    related[dish_id] += overlap
    address = db.scalar(select(Address).where(Address.user_id == user.id).order_by(Address.is_default.desc()).limit(1))
    candidates = db.execute(select(Dish, Kitchen).join(Kitchen, Kitchen.id == Dish.kitchen_id).where(
        Dish.status == "approved", Dish.portions_available > 0,
        or_(Dish.is_surplus.is_(False), Dish.order_by > datetime.now(timezone.utc)),
        Kitchen.status == "active", Kitchen.training_verified.is_(True),
        Kitchen.latitude.is_not(None), Kitchen.longitude.is_not(None),
    )).all()
    ranked = []
    for dish, kitchen in candidates:
        distance = None
        if address and address.latitude is not None and address.longitude is not None:
            distance = distance_km(address.latitude, address.longitude, kitchen.latitude, kitchen.longitude)
            if distance > float(os.getenv("MAX_DELIVERY_KM", "10")):
                continue
        # Association, repeat orders, and recent sales all use observed orders. Stock is a live constraint.
        score = min(20, related[dish.id] * 4) + min(15, own[dish.id] * 5) + min(10, familiar[kitchen.id] * 2) + min(15, recent_sales[dish.id])
        if distance is not None:
            score += max(0, 10 - int(distance))
        score += min(5, dish.portions_available)
        reason = ("You have ordered this dish before" if own[dish.id] else
                  "Buyers with similar orders also chose this" if related[dish.id] else
                  "From a kitchen you have ordered from" if familiar[kitchen.id] else
                  "Popular recently and available now" if recent_sales[dish.id] else
                  "Available now")
        ranked.append((score, dish, kitchen, reason, distance))
    ranked.sort(key=lambda row: (row[0], row[1].created_at), reverse=True)
    return {
        "items": [
            {
                "id": dish.id,
                "vendor_id": kitchen.id,
                "vendor_name": kitchen.name,
                "area": kitchen.area,
                "name": dish.name,
                "description": dish.description,
                "price_pkr": dish.price_pkr,
                "portion_size": dish.portion_size,
                "image_url": dish.image_url,
                "portions_available": dish.portions_available,
                "portions_total": dish.portions_total,
                "is_surplus": dish.is_surplus,
                "prepared_at": dish.prepared_at,
                "order_by": dish.order_by,
                "orderable_now": True,
                "tag": dish.tag,
                "status": dish.status,
                "is_sample": False,
                "is_demo": dish.kitchen.owner.email.endswith("@demo.nearbites.invalid"),
                "sold": recent_sales[dish.id],
                "match_score": score,
                "reason": reason,
                "distance_km": round(distance, 1) if distance is not None else None,
            }
            for score, dish, kitchen, reason, distance in ranked[:limit]
        ],
        "method": "Delivered-order item associations, buyer history, recent sales, live portions and delivery radius; score is a ranking aid, not a probability",
    }


@router.get("/admin/buyers")
def admin_buyers(admin: Admin, db: Db, q: str | None = None) -> dict:
    stmt = select(User).where(User.role != "admin")
    if q:
        stmt = stmt.where(User.email.ilike(f"%{q}%"))
    rows = db.scalars(stmt.limit(100)).all()
    return {
        "items": [
            {
                "id": row.id,
                "name": row.name,
                "email": row.email,
                "role": row.role,
                "email_verified": row.email_verified,
                "is_sample": row.email.endswith("@demo.nearbites.invalid"),
                "orders": db.scalar(
                    select(func.count()).select_from(Order).where(Order.buyer_id == row.id)
                ) or 0,
            }
            for row in rows
        ]
    }


@router.get("/admin/vendors/{vendor_id}")
def admin_vendor_detail(vendor_id: str, admin: Admin, db: Db) -> dict:
    kitchen = db.get(Kitchen, vendor_id)
    if kitchen is None:
        raise HTTPException(404, "Kitchen not found")
    owner = db.get(User, kitchen.owner_id)
    return {
        "id": kitchen.id,
        "name": kitchen.name,
        "area": kitchen.area,
        "status": kitchen.status,
        "training_verified": kitchen.training_verified,
        "owner": {"id": owner.id, "name": owner.name, "email": owner.email},
        "orders": db.scalar(
            select(func.count()).select_from(Order).where(Order.kitchen_id == kitchen.id)
        ) or 0,
        "open_hygiene_reports": db.scalar(
            select(func.count()).select_from(HygieneReport).where(
                HygieneReport.kitchen_id == kitchen.id, HygieneReport.status == "open"
            )
        ) or 0,
    }


@router.get("/admin/hygiene/flags")
def admin_hygiene_flags(admin: Admin, db: Db) -> dict:
    rows = db.scalars(
        select(HygieneReport)
        .where(HygieneReport.status == "open")
        .order_by(HygieneReport.created_at.desc())
    ).all()
    return {
        "items": [
            {
                "id": row.id,
                "order_id": row.order_id,
                "vendor_id": row.kitchen_id,
                "description": row.description,
                "status": row.status,
                "created_at": row.created_at,
                "is_demo": db.get(Kitchen, row.kitchen_id).owner.email.endswith("@demo.nearbites.invalid"),
            }
            for row in rows
        ]
    }


@router.patch("/admin/hygiene/flags/{flag_id}")
def decide_hygiene_flag(flag_id: str, payload: ReportDecisionIn, admin: Admin, db: Db) -> dict:
    row = db.get(HygieneReport, flag_id)
    if row is None:
        raise HTTPException(404, "Report not found")
    if row.status != "open":
        raise HTTPException(409, "Report already reviewed")
    row.status = payload.status
    db.add(
        ModerationEvent(
            actor_id=admin.id,
            target_type="hygiene_report",
            target_id=row.id,
            action=payload.status,
            reason=payload.reason,
        )
    )
    db.commit()
    return {"id": row.id, "status": row.status}


@router.get("/admin/hygiene/watchlist")
def admin_watchlist(admin: Admin, db: Db) -> dict:
    threshold = int(setting(db, "hygiene_flag_threshold", "3"))
    rows = db.execute(
        select(HygieneReport.kitchen_id, func.count(HygieneReport.id))
        .where(HygieneReport.status == "open")
        .group_by(HygieneReport.kitchen_id)
        .having(func.count(HygieneReport.id) >= threshold)
    ).all()
    return {
        "items": [
            {"vendor_id": vendor_id, "name": db.get(Kitchen, vendor_id).name, "open_flags": count}
            for vendor_id, count in rows
        ]
    }


@router.post("/admin/vendors/{vendor_id}/suspension")
def suspend_vendor(vendor_id: str, payload: ReasonIn, admin: Admin, db: Db) -> dict:
    kitchen = db.get(Kitchen, vendor_id)
    if kitchen is None:
        raise HTTPException(404, "Kitchen not found")
    kitchen.status = "suspended"
    db.add(
        ModerationEvent(
            actor_id=admin.id,
            target_type="kitchen",
            target_id=vendor_id,
            action="suspend",
            reason=payload.reason,
        )
    )
    db.commit()
    return {"vendor_id": vendor_id, "status": kitchen.status}


@router.delete("/admin/vendors/{vendor_id}/suspension")
def reinstate_vendor(vendor_id: str, admin: Admin, db: Db) -> dict:
    kitchen = db.get(Kitchen, vendor_id)
    if kitchen is None:
        raise HTTPException(404, "Kitchen not found")
    if kitchen.status != "suspended":
        raise HTTPException(409, "Kitchen is not suspended")
    kitchen.status = "active"
    db.add(
        ModerationEvent(
            actor_id=admin.id,
            target_type="kitchen",
            target_id=vendor_id,
            action="reinstate",
        )
    )
    db.commit()
    return {"vendor_id": vendor_id, "status": kitchen.status}


@router.get("/admin/orders")
def admin_orders(admin: Admin, db: Db, status: str | None = None) -> dict:
    stmt = select(Order)
    if status:
        stmt = stmt.where(Order.status == status)
    rows = db.scalars(stmt.order_by(Order.placed_at.desc()).limit(100)).all()
    return {
        "items": [
            {
                "id": row.id,
                "buyer_id": row.buyer_id,
                "vendor_id": row.kitchen_id,
                "vendor_name": db.get(Kitchen, row.kitchen_id).name,
                "buyer_name": db.get(User, row.buyer_id).name,
                "status": row.status,
                "payment_status": row.payment_status,
                "total_pkr": row.total_pkr,
                "placed_at": row.placed_at,
                "is_demo": db.get(Kitchen, row.kitchen_id).owner.email.endswith("@demo.nearbites.invalid"),
            }
            for row in rows
        ]
    }


@router.patch("/admin/orders/{order_id}/status")
def admin_order_status(order_id: str, payload: AdminStatusIn, admin: Admin, db: Db) -> dict:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Order not found")
    allowed = {
        "placed": {"cancelled"},
        "accepted": {"cancelled"},
        "cooking": {"cancelled"},
        "ready": {"cancelled"},
        "out_for_delivery": {"cancelled"},
    }
    if payload.status not in allowed.get(order.status, set()):
        raise HTTPException(409, "Invalid order status transition")
    if payload.status == "cancelled" and order.status in {"placed", "accepted"}:
        for dish_id, quantity in db.execute(
            select(OrderItem.dish_id, OrderItem.quantity).where(OrderItem.order_id == order.id)
        ):
            dish = db.get(Dish, dish_id)
            dish.portions_available += quantity
    order.status = payload.status
    db.add(OrderStatusEvent(order_id=order.id, actor_id=admin.id, status=payload.status))
    db.commit()
    buyer = db.get(User, order.buyer_id)
    if buyer:
        notify(db, buyer, "NearBites delivery update", f"Order {order.id} is now {payload.status}.")
    return {"id": order.id, "status": order.status}


def setting(db: Session, key: str, fallback: str) -> str:
    row = db.get(AdminSetting, key)
    return row.value if row else fallback


@router.post("/admin/orders/{order_id}/correction")
def admin_order_correction(order_id: str, payload: OrderCorrectionIn, admin: Admin, db: Db) -> dict:
    """Undo a seller's handoff or cash confirmation after a dispute; sellers own the routine steps."""
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Order not found")
    if payload.correction == "cash_not_received":
        if order.payment_status != "paid" or order.payment_method != "cod":
            raise HTTPException(409, "Only a cash order marked paid can be reopened")
        order.payment_status = "unpaid"
    else:
        if order.status != "delivered" or order.payment_status == "paid":
            raise HTTPException(409, "Reopen the cash payment first, then the delivery")
        order.status = "out_for_delivery"
        db.add(OrderStatusEvent(order_id=order.id, actor_id=admin.id, status="out_for_delivery"))
    db.add(ModerationEvent(actor_id=admin.id, target_type="order", target_id=order.id,
                           action=payload.correction, reason=payload.reason.strip()))
    db.commit()
    return {"id": order.id, "status": order.status, "payment_status": order.payment_status}


@router.get("/admin/settings")
def get_settings(admin: Admin, db: Db) -> dict:
    return {
        "hygiene_flag_threshold": int(setting(db, "hygiene_flag_threshold", "3")),
        "review_sla_hours": int(setting(db, "review_sla_hours", "24")),
        "notifications_enabled": setting(db, "notifications_enabled", "true") == "true",
    }


@router.patch("/admin/settings")
def save_settings(payload: SettingsIn, admin: Admin, db: Db) -> dict:
    for key, value in payload.model_dump().items():
        row = db.get(AdminSetting, key)
        if row is None:
            row = AdminSetting(key=key, value=str(value).lower())
            db.add(row)
        else:
            row.value = str(value).lower()
            row.updated_at = datetime.now(timezone.utc)
        db.add(
            ModerationEvent(
                actor_id=admin.id,
                target_type="setting",
                target_id=key,
                action="update",
                reason=str(value),
            )
        )
    db.commit()
    return payload.model_dump()
