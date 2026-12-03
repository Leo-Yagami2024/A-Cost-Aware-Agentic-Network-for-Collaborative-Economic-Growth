from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


# --- Attribute / Entity Schemas ---


class AttributeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_id: int
    key: str
    value: str
    is_confirmed: bool


class InventoryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_id: int
    item_name: str
    unit: str
    stock: float
    reorder_level: float
    unit_price: float


class EntityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: str
    category: str
    description: str
    lat: float
    lng: float
    price_tier: str
    monthly_spend: float
    rating: float
    owner_name: str
    phone: str
    follower_count: int
    niche: str
    audience_city_pct: float
    created_at: datetime
    attributes: list[AttributeOut] = []
    inventory_items: list[InventoryItemOut] = []


class BusinessCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    type: Literal["business", "freelancer", "influencer", "supplier"] = "business"
    category: str = Field(default="general", max_length=100)
    description: str = Field(..., min_length=10)
    lat: float = 18.5074
    lng: float = 73.8077
    price_tier: Literal["budget", "mid", "premium"] = "mid"
    monthly_spend: float = 15000.0
    owner_name: str = ""
    phone: str = ""
    use_mock: bool = False


class GeminiProfileExtraction(BaseModel):
    business_type: str
    confirmed_products: list[str] = []
    inferred_products: list[str] = []
    confirmed_intents: list[str] = []
    inferred_intents: list[str] = []
    potential_partners: list[str] = []
    potential_requirements: list[str] = []


class ScoreBreakdown(BaseModel):
    audience_overlap: float
    complementarity: float
    geo_compatibility: float
    economic_benefit: float
    risk: float
    total_score: float


class MatchCandidate(BaseModel):
    entity_id: int
    name: str
    type: str
    category: str
    relation_suggestion: str
    distance_km: float
    is_virtual: bool
    breakdown: ScoreBreakdown


class BusinessOnboardResponse(BaseModel):
    entity: EntityOut
    profile: GeminiProfileExtraction
    virtual_edges_created: int
    matches: list[MatchCandidate]
    llm_meta: dict[str, Any] = {}


# --- Graph Schemas ---


class GraphNode(BaseModel):
    id: int
    name: str
    type: str
    category: str
    price_tier: str
    rating: float
    lat: float
    lng: float
    description: str
    degree: int = 0
    community_id: int = 0


class GraphEdge(BaseModel):
    id: int
    source: int
    target: int
    relation_type: str
    weight: float
    is_virtual: bool


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class CommunityOut(BaseModel):
    community_id: int
    member_ids: list[int]
    members: list[dict[str, Any]]
    top_categories: list[str]


# --- Gemini Structured Outputs ---


class OpportunityEvaluation(BaseModel):
    compatible: bool
    synergy_summary: str
    recommended_collaboration: str
    estimated_monthly_value_inr: float
    confidence: float


class NegotiationProposal(BaseModel):
    proposed_price_inr: float
    quantity: float
    delivery_days: int
    margin_pct: float
    terms: str
    rationale: str


class CounterofferEvaluation(BaseModel):
    decision: Literal["accept", "counter", "reject"]
    counter_price_inr: float | None = None
    reasoning: str


class CampaignBrief(BaseModel):
    title: str
    target_audience: str
    channels: list[str]
    key_message: str
    deliverables: list[str]
    estimated_reach: int
    budget_inr: float


# --- Negotiation, Procurement, Demand, Campaign Requests/Responses ---


class NegotiateRequest(BaseModel):
    initiator_id: int
    partner_id: int
    item_or_service: str = "Wholesale Artisan Cakes"
    quantity: float = 50.0
    max_spend_inr: float = 25000.0
    min_margin_pct: float = 15.0
    max_delivery_days: int = 3
    use_mock: bool = False


class NegotiationRoundOut(BaseModel):
    round_number: int
    actor: str
    action: str
    proposed_price_inr: float
    margin_pct: float
    delivery_days: int
    terms: str
    valid: bool
    violation_reason: str | None = None


class NegotiateResponse(BaseModel):
    status: Literal["agreed", "rejected", "max_rounds_reached"]
    initiator_name: str
    partner_name: str
    rounds: list[NegotiationRoundOut]
    final_price_inr: float | None = None
    constraint_violations: int
    llm_meta: dict[str, Any] = {}


class ProcureRequest(BaseModel):
    item_name: str = "All-Purpose Flour"
    entity_ids: list[int] | None = None


class ProcurementPoolOut(BaseModel):
    id: int | None = None
    name: str
    item_name: str
    member_ids: list[int]
    member_names: list[str]
    total_quantity: float
    base_unit_price: float
    discounted_unit_price: float
    discount_pct: float
    estimated_savings: float
    supplier_id: int | None = None
    supplier_name: str | None = None
    status: str


class DemandEventRequest(BaseModel):
    entity_id: int | None = None
    item_name: str = "All-Purpose Flour"
    demand_delta: float = 60.0
    description: str = "Festival weekend cake order surge"
    use_mock: bool = False


class SupplierRankOut(BaseModel):
    supplier_id: int
    supplier_name: str
    unit_price: float
    available_stock: float
    distance_km: float
    score: float


class DemandEventResponse(BaseModel):
    entity_id: int
    entity_name: str
    item_name: str
    previous_stock: float
    projected_stock: float
    reorder_level: float
    shortage_detected: bool
    shortage_quantity: float
    ranked_suppliers: list[SupplierRankOut]
    gemini_invoked: bool
    gemini_reason: str
    proposal: dict[str, Any]
    llm_meta: dict[str, Any] = {}


class CampaignRequest(BaseModel):
    entity_ids: list[int]
    goal: str = "Local cross-promotion and customer acquisition"
    budget_inr: float = 12000.0
    use_mock: bool = False


class CampaignResponse(BaseModel):
    participants: list[str]
    brief: CampaignBrief
    llm_meta: dict[str, Any] = {}


# --- Cost & Benchmark ---


class CostMetricsResponse(BaseModel):
    total_calls: int
    cache_hits: int
    fallback_calls: int
    constraint_violations: int
    total_tokens_in: int
    total_tokens_out: int
    avg_latency_ms: float
    estimated_cost_usd: float
    recent_logs: list[dict[str, Any]]


class BenchmarkRequest(BaseModel):
    business_id: int | None = None
    k: int = 5
    use_mock: bool = False


class PipelineMetrics(BaseModel):
    tokens_in: int
    tokens_out: int
    total_tokens: int
    api_calls: int
    latency_ms: float
    precision_at_k: float
    constraint_violations: int
    recommended_ids: list[int]
    recommended_names: list[str]


class BenchmarkResponse(BaseModel):
    business_id: int
    business_name: str
    k: int
    ground_truth_ids: list[int]
    baseline: PipelineMetrics
    guildforge: PipelineMetrics
    token_savings_pct: float
    latency_speedup: float
