import json
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


VALID_ROLES = ("BAT", "BOWL", "AR", "WK")


class SetRowSchema(BaseModel):
    """Validated schema for a single row in sets.csv."""

    name: str = Field(..., min_length=1, max_length=100)
    set_order: int = Field(..., ge=1)
    base_price: int = Field(..., gt=0)
    bid_timer_seconds: int | None = Field(default=None, gt=0)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("Set name must be a non-empty string")
        return v.strip()

    @field_validator("bid_timer_seconds", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: Any) -> Any:
        if v == "" or v is None:
            return None
        return v


class PlayerRowSchema(BaseModel):
    """Validated schema for a single row in players.csv."""

    name: str = Field(..., min_length=1, max_length=120)
    role: Literal["BAT", "BOWL", "AR", "WK"]
    country: str = Field(..., min_length=1, max_length=80)
    is_overseas: bool
    set_name: str = Field(..., min_length=1, max_length=100)
    base_price_override: int | None = Field(default=None, gt=0)
    sim_stats: dict[str, Any] | None = None

    @field_validator("name", "country", "set_name", mode="before")
    @classmethod
    def strip_text(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("Text field must be a non-empty string")
        return v.strip()

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError("Role must be a string")
        upper = v.strip().upper()
        if upper not in VALID_ROLES:
            raise ValueError(f"Invalid role '{v}'. Must be one of {VALID_ROLES}")
        return upper

    @field_validator("is_overseas", mode="before")
    @classmethod
    def parse_bool(cls, v: Any) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            low = v.strip().lower()
            if low in ("true", "1", "yes", "y"):
                return True
            if low in ("false", "0", "no", "n"):
                return False
        raise ValueError(f"Invalid boolean for is_overseas: '{v}'")

    @field_validator("base_price_override", mode="before")
    @classmethod
    def empty_price_to_none(cls, v: Any) -> Any:
        if v == "" or v is None:
            return None
        val = int(v)
        if val <= 0:
            raise ValueError("base_price_override must be positive (or empty)")
        return val

    @field_validator("sim_stats", mode="before")
    @classmethod
    def parse_sim_stats(cls, v: Any) -> dict[str, Any] | None:
        if v == "" or v is None:
            return None
        if isinstance(v, dict):
            return v
        if isinstance(v, str):
            parsed = json.loads(v)
            if not isinstance(parsed, dict):
                raise ValueError("sim_stats JSON must decode to an object")
            return parsed
        raise ValueError("sim_stats must be a JSON object string or empty")
