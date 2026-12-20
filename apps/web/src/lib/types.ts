export type Role = "manager" | "advisor";

export type ApiUser = {
  id: string;
  full_name: string;
  phone: string;
  email: string | null;
  role: Role;
  is_active: boolean;
  must_change_password: boolean;
  theme_override: "light" | "dark" | null;
  currency_override: "toman" | "rial" | null;
};

export type ApiAgency = {
  id: string;
  name: string;
  slug: string;
  plan: "solo" | "small" | "large";
  seat_limit: number;
  default_theme: "light" | "dark";
  default_currency: "toman" | "rial";
};

export type MeResponse = { user: ApiUser; agency: ApiAgency };

export type LoginResponse = {
  access_token: string;
  expires_at: string;
  must_change_password: boolean;
  user: ApiUser;
};

export type ApiErrorBody = { error: { code: string; message: string } };
