from pydantic import BaseModel, ConfigDict, Field


class SignupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    city: str = Field(default="Charlotte, NC", min_length=2, max_length=80)
    zip_code: str = Field(default="", max_length=16)
    neighborhood: str = Field(default="", max_length=80)
    accept_terms: bool = False
    is_adult: bool = False


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    avatar_url: str | None = Field(default=None, max_length=500)
    bio: str | None = Field(default=None, max_length=400)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    zip_code: str | None = Field(default=None, max_length=16)
    neighborhood: str | None = Field(default=None, max_length=80)
    rounded_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    rounded_lng: float | None = Field(default=None, ge=-180.0, le=180.0)


class DeletionRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(default="", max_length=500)
