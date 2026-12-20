import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import Currency, Plan, Role, Theme


class LoginRequest(BaseModel):
    phone: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    theme_override: Theme | None
    currency_override: Currency | None

    id: uuid.UUID
    full_name: str
    phone: str
    email: str | None
    role: Role
    is_active: bool
    must_change_password: bool


class UpdatePreferencesRequest(BaseModel):
    theme_override: Theme | None = None
    currency_override: Currency | None = None


class UpdateAgencySettingsRequest(BaseModel):
    default_theme: Theme
    default_currency: Currency
    
class AgencyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    default_theme: Theme
    default_currency: Currency
    id: uuid.UUID
    name: str
    slug: str
    plan: Plan
    seat_limit: int


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    must_change_password: bool
    user: UserOut


class MeResponse(BaseModel):
    user: UserOut
    agency: AgencyOut


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class UpdateProfileRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=254)
