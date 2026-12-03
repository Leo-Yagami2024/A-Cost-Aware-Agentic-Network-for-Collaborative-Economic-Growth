const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

let authToken: string | null = localStorage.getItem('gf_token');

export function setApiToken(token: string | null) {
  authToken = token;
  if (token) {
    localStorage.setItem('gf_token', token);
  } else {
    localStorage.removeItem('gf_token');
  }
}

export function getApiToken(): string | null {
  return authToken;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options?.headers as Record<string, string>) || {}),
  };
  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export type UserRole = 'business' | 'freelancer' | 'influencer' | 'supplier';

export interface DemoAccount {
  email: string;
  role: UserRole;
  display_name: string;
  entity_id: number;
  entity_name: string;
  category: string;
  is_new_user: boolean;
}

export interface UserBundle {
  user: {
    id: number;
    email: string;
    role: UserRole;
    display_name: string;
    entity_id: number;
    is_new_user: boolean;
  };
  entity: {
    id: number;
    name: string;
    type: string;
    category: string;
    description: string;
    lat: number;
    lng: number;
    price_tier: string;
    rating: number;
    follower_count: number;
    niche: string;
    audience_city_pct: number;
  };
  mandate: {
    enabled: boolean;
    agent_status: string;
    max_spend_inr: number;
    min_margin_pct: number;
    max_rounds: number;
    auto_approve_threshold_inr: number;
    allowed_categories: string[];
    tone: string;
    radius_km: number;
    interests: string[];
  };
  reach: {
    reach_score: number;
    first_degree_count: number;
    second_degree_count: number;
  };
  unread_notifications: number;
}

export interface EgoNode {
  id: number;
  name: string;
  type: UserRole;
  category: string;
  description: string;
  rating: number;
  price_tier: string;
  hop: number;
  distance_km: number;
  relationship_type: string;
  strength: number;
  deal_value: number;
  last_interaction: string | null;
  status: 'self' | 'confirmed' | 'virtual' | 'negotiating';
  community_id: number;
  shared_audience: string[];
  why: string;
  follower_count: number;
  breakdown: {
    audience_overlap: number;
    complementarity: number;
    geo_compatibility: number;
    economic_benefit: number;
    risk: number;
    total_score: number;
  };
}

export interface EgoLink {
  id: number;
  source: number | EgoNode;
  target: number | EgoNode;
  relation_type: string;
  weight: number;
  is_virtual: boolean;
  status: 'confirmed' | 'virtual' | 'negotiating';
  deal_value: number;
}

export interface EgoNetworkResponse {
  center_id: number;
  nodes: EgoNode[];
  links: EgoLink[];
  stats: {
    connections: number;
    second_degree_reach: number;
    communities: number;
    reach_score: number;
  };
  network_effect: {
    summary: string;
    reach_score: number;
  };
}

export interface NegotiationItem {
  id: number;
  initiator_id: number;
  initiator_name: string;
  partner_id: number;
  partner_name: string;
  other_id: number;
  other_name: string;
  other_type: string;
  other_category: string;
  direction: 'inbound' | 'outbound';
  item_or_service: string;
  relation_type: string;
  goal: string;
  quantity: number;
  max_spend_inr: number;
  min_margin_pct: number;
  max_delivery_days: number;
  proposed_price_inr: number;
  final_price_inr: number | null;
  margin_pct: number;
  delivery_days: number;
  state: string;
  round_count: number;
  messages: Array<{
    round: number;
    actor: string;
    action: string;
    price_inr: number;
    margin_pct: number;
    delivery_days: number;
    terms: string;
    valid: boolean;
    timestamp: string;
  }>;
  constraint_violations: number;
  est_savings_inr: number;
  reach_gain: number;
  unread: boolean;
  created_at: string;
  updated_at: string;
}

export const api = {
  // Auth
  getDemoAccounts: () => request<DemoAccount[]>('/auth/demo-accounts'),
  login: (email: string, password: string) =>
    request<UserBundle & { access_token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: {
    email: string;
    password: string;
    display_name: string;
    business_name: string;
    role: UserRole;
    category: string;
    description: string;
  }) =>
    request<UserBundle & { access_token: string }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getMe: () => request<UserBundle>('/me'),
  getDashboard: () => request<any>('/dashboard/me'),
  getMandate: () => request<UserBundle['mandate']>('/mandate/me'),
  updateMandate: (payload: UserBundle['mandate']) =>
    request<UserBundle['mandate']>('/mandate/me', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  // Network
  getMyNetwork: (depth = 2) => request<EgoNetworkResponse>(`/network/me?depth=${depth}`),
  getShortestPath: (targetId: number) =>
    request<{ connected: boolean; path: number[]; path_names: string[] }>(`/network/path/${targetId}`),
  getGlobalGraph: () => request<{ nodes: any[]; edges: any[] }>('/graph'),

  // Onboarding & Explorer
  previewProfile: (description: string, category_hint = 'general') =>
    request<any>('/onboarding/profile-preview', {
      method: 'POST',
      body: JSON.stringify({ description, category_hint }),
    }),
  completeWizard: (payload: any) =>
    request<any>('/onboarding/wizard', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  exploreStores: (params: Record<string, string | number>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== '' && v !== undefined && v !== null) qs.set(k, String(v));
    });
    return request<any[]>(`/explorer/stores?${qs.toString()}`);
  },
  getChecklist: () => request<any>('/checklist/me'),

  // Negotiations & Notifications
  getNegotiations: () => request<NegotiationItem[]>('/negotiations'),
  getNegotiation: (id: number) => request<NegotiationItem>(`/negotiations/${id}`),
  startNegotiation: (payload: {
    partner_id: number;
    item_or_service: string;
    goal: string;
    relation_type: string;
    quantity?: number;
    max_spend_inr?: number;
    terms?: string;
  }) =>
    request<NegotiationItem>('/negotiations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  approveNegotiation: (id: number) =>
    request<any>(`/negotiations/${id}/approve`, { method: 'POST' }),
  rejectNegotiation: (id: number) =>
    request<NegotiationItem>(`/negotiations/${id}/reject`, { method: 'POST' }),
  counterNegotiation: (id: number, price_inr: number, terms: string) =>
    request<NegotiationItem>(`/negotiations/${id}/counter`, {
      method: 'POST',
      body: JSON.stringify({ price_inr, terms }),
    }),
  getNotifications: () => request<any[]>('/notifications'),
  markNotificationsRead: () => request<any>('/notifications/read-all', { method: 'POST' }),

  // Marketing
  getMarketingOverview: () => request<any>('/marketing/overview'),
  createCampaign: (payload: {
    goal: string;
    partner_id?: number | null;
    budget_inr: number;
    offer_text: string;
  }) =>
    request<any>('/marketing/campaign', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updatePost: (postId: number, payload: { scheduled_day?: number; status?: string; content?: string }) =>
    request<any>(`/marketing/posts/${postId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // Workspace, Procurement, Insights & Demo
  getWorkspaceData: () => request<any>('/workspace/data'),
  procurePool: (item_name: string) =>
    request<any>('/agents/procure', {
      method: 'POST',
      body: JSON.stringify({ item_name }),
    }),
  simulateDemand: (payload: {
    entity_id?: number;
    item_name: string;
    demand_delta: number;
    description: string;
  }) =>
    request<any>('/events/demand', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getCostMetrics: () => request<any>('/metrics/cost'),
  runBenchmark: (business_id?: number, k = 5) =>
    request<any>('/benchmark', {
      method: 'POST',
      body: JSON.stringify({ business_id, k }),
    }),
  demoFastForward: () => request<any>('/demo/fast-forward', { method: 'POST' }),
};

export const STREAM_BASE_URL = `${API_BASE}/stream`;
