from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Entity(Base):
    __tablename__ = "entities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    type: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )  # business | freelancer | influencer | supplier
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lat: Mapped[float] = mapped_column(Float, nullable=False, default=18.5074)
    lng: Mapped[float] = mapped_column(Float, nullable=False, default=73.8077)
    price_tier: Mapped[str] = mapped_column(String(30), nullable=False, default="mid")
    monthly_spend: Mapped[float] = mapped_column(Float, nullable=False, default=15000.0)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=4.2)
    owner_name: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    phone: Mapped[str] = mapped_column(String(50), nullable=False, default="")
    follower_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    niche: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    audience_city_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    attributes: Mapped[list["Attribute"]] = relationship(
        "Attribute", back_populates="entity", cascade="all, delete-orphan"
    )
    inventory_items: Mapped[list["InventoryItem"]] = relationship(
        "InventoryItem", back_populates="entity", cascade="all, delete-orphan"
    )
    demand_events: Mapped[list["DemandEvent"]] = relationship(
        "DemandEvent", back_populates="entity", cascade="all, delete-orphan"
    )


class Attribute(Base):
    __tablename__ = "attributes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    value: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    is_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    entity: Mapped["Entity"] = relationship("Entity", back_populates="attributes")


class Edge(Base):
    __tablename__ = "edges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relation_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    is_virtual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deal_value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    last_interaction: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(40), nullable=False, default="kg")
    stock: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reorder_level: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)

    entity: Mapped["Entity"] = relationship("Entity", back_populates="inventory_items")


class DemandEvent(Base):
    __tablename__ = "demand_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_name: Mapped[str] = mapped_column(String(120), nullable=False)
    demand_delta: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    entity: Mapped["Entity"] = relationship("Entity", back_populates="demand_events")


class LLMCallLog(Base):
    __tablename__ = "llm_call_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(String(80), nullable=False, default="system")
    model: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cache_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fallback_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    constraint_violation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CacheEntry(Base):
    __tablename__ = "cache_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    prompt_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    task_type: Mapped[str] = mapped_column(String(80), nullable=False)
    response_json: Mapped[str] = mapped_column(Text, nullable=False)
    tokens_saved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ProcurementPool(Base):
    __tablename__ = "procurement_pools"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    item_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    member_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    total_quantity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    base_unit_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    discounted_unit_price: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    discount_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_savings: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    supplier_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="proposed")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# --- New Product Tables ---


class UserAccount(Base):
    __tablename__ = "user_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # business | freelancer | influencer | supplier
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    display_name: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    is_new_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AgentMandate(Base):
    __tablename__ = "agent_mandates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    agent_status: Mapped[str] = mapped_column(String(30), nullable=False, default="Active")
    max_spend_inr: Mapped[float] = mapped_column(Float, nullable=False, default=25000.0)
    min_margin_pct: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    max_rounds: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    auto_approve_threshold_inr: Mapped[float] = mapped_column(
        Float, nullable=False, default=12000.0
    )
    allowed_categories_json: Mapped[str] = mapped_column(
        Text, nullable=False, default='["bakery","cafe","supplier","influencer","freelancer"]'
    )
    tone: Mapped[str] = mapped_column(String(40), nullable=False, default="collaborative")
    radius_km: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    interests_json: Mapped[str] = mapped_column(
        Text, nullable=False, default='["suppliers","cross_promo","influencers"]'
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Negotiation(Base):
    __tablename__ = "negotiations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    initiator_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_or_service: Mapped[str] = mapped_column(String(200), nullable=False)
    relation_type: Mapped[str] = mapped_column(String(60), nullable=False, default="COMPLEMENTS")
    goal: Mapped[str] = mapped_column(String(100), nullable=False, default="supply")
    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    max_spend_inr: Mapped[float] = mapped_column(Float, nullable=False, default=25000.0)
    min_margin_pct: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    max_delivery_days: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    proposed_price_inr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    final_price_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    margin_pct: Mapped[float] = mapped_column(Float, nullable=False, default=18.0)
    delivery_days: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    state: Mapped[str] = mapped_column(
        String(40), nullable=False, default="PROPOSED", index=True
    )  # DISCOVERED | PROPOSED | COUNTERED | AGREED | REJECTED | PENDING_APPROVAL | CONFIRMED
    round_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    messages_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    constraint_violations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    est_savings_inr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reach_gain: Mapped[float] = mapped_column(Float, nullable=False, default=4.5)
    unread_by_initiator: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    unread_by_partner: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    kind: Mapped[str] = mapped_column(String(40), nullable=False, default="system")
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    link_tab: Mapped[str] = mapped_column(String(40), nullable=False, default="dashboard")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="SET NULL"), nullable=True
    )
    goal: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    platform_content_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    estimated_reach: Mapped[int] = mapped_column(Integer, nullable=False, default=5000)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    campaign_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=True
    )
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[str] = mapped_column(String(40), nullable=False, default="Instagram")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_day: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="scheduled")
    impressions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ReferralCode(Base):
    __tablename__ = "referral_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    campaign_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=True
    )
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="SET NULL"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    offer_text: Mapped[str] = mapped_column(String(200), nullable=False, default="15% off")
    redemptions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ReachMetric(Base):
    __tablename__ = "reach_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_label: Mapped[str] = mapped_column(String(20), nullable=False)
    reach_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    impressions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    redemptions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_customers: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
