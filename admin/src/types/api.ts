export interface AdminLoginIn {
  email: string;
  password: string;
}

export interface AdminTokenOut {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface AdminUserListItem {
  id: number;
  telegram_id: number;
  username: string | null;
  first_name: string | null;
  created_at: string;
  consent_biometric_at: string | null;
  generations_balance: number;
}

export interface AdminGenerationItem {
  id: string;
  user_id: number;
  status: string;
  provider: string | null;
  cost_usd: number | null;
  created_at: string;
  finished_at: string | null;
}

export interface AdminStatsOut {
  total_users: number;
  new_users_24h: number;
  generations_total: number;
  generations_24h: number;
  generations_succeeded_24h: number;
  generations_failed_24h: number;
  revenue_stars_24h: number;
  cost_usd_24h: number;
}
