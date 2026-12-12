import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

VALID_ROLES = ("BAT", "BOWL", "AR", "WK")
ROLE_ALIASES = {
    "BA": "BAT",
    "BAT": "BAT",
    "B": "BOWL",
    "BOWL": "BOWL",
    "AR": "AR",
    "WK": "WK",
}


def parse_price_to_lakhs(value: Any, *, allow_rupees: bool = False) -> int | None:
    """Convert price strings ('2cr', '0.3cr', '200') or Rupee integers (20000000) into integer Lakhs."""
    if value == "" or value is None:
        return None
    if isinstance(value, str):
        raw = value.strip().lower().replace(",", "")
        if not raw:
            return None
        match = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*cr", raw)
        if match:
            lakhs = round(float(match.group(1)) * 100)
            if lakhs <= 0:
                raise ValueError("base_price must be positive")
            return lakhs
        match_l = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*l", raw)
        if match_l:
            lakhs = round(float(match_l.group(1)))
            if lakhs <= 0:
                raise ValueError("base_price must be positive")
            return lakhs
        val = int(float(raw))
    else:
        val = int(value)

    if val <= 0:
        raise ValueError("Price must be positive")
    if allow_rupees and val >= 100000:
        return val // 100000
    return val


class SetRowSchema(BaseModel):
    """Validated schema for a single row in sets.csv or auction_sets_with_codes.xlsx."""

    name: str = Field(..., min_length=1, max_length=100)
    code: str | None = Field(default=None, max_length=20)
    set_order: int = Field(..., ge=1)
    base_price: int = Field(..., gt=0)
    bid_timer_seconds: int | None = Field(default=None, gt=0)

    @model_validator(mode="before")
    @classmethod
    def map_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            normalized = dict(data)
            if "code" not in normalized and "game_set_code" in normalized:
                normalized["code"] = normalized["game_set_code"]
            return normalized
        return data

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("Set name must be a non-empty string")
        return v.strip()

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, v: Any) -> str | None:
        if v == "" or v is None:
            return None
        return str(v).strip().upper()

    @field_validator("base_price", mode="before")
    @classmethod
    def parse_base_price(cls, v: Any) -> int:
        parsed = parse_price_to_lakhs(v, allow_rupees=True)
        if parsed is None or parsed <= 0:
            raise ValueError("base_price must be positive")
        return parsed

    @field_validator("bid_timer_seconds", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: Any) -> Any:
        if v == "" or v is None:
            return None
        return int(v)


class PlayerRowSchema(BaseModel):
    """Validated schema for a single row in players.csv or IPL_2027_Game_Ready_Final.csv."""

    external_id: str | None = Field(default=None, max_length=40)
    name: str = Field(..., min_length=1, max_length=120)
    role: Literal["BAT", "BOWL", "AR", "WK"]
    country: str = Field(..., min_length=1, max_length=80)
    is_overseas: bool
    set_ref: str = Field(..., min_length=1, max_length=100)  # set_name or game_set code
    base_price_lakhs: int | None = Field(default=None, gt=0)
    ovr: int | None = Field(default=None, ge=0, le=100)
    batting_position: str | None = Field(default=None, max_length=30)
    game_order: int | None = Field(default=None, ge=1)
    sim_stats: dict[str, Any] | None = None

    @model_validator(mode="before")
    @classmethod
    def map_dataset_columns(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        d = dict(data)

        if "external_id" not in d and "player_id" in d:
            d["external_id"] = d["player_id"] or None

        if "is_overseas" not in d and "overseas" in d:
            d["is_overseas"] = d["overseas"]

        if "set_ref" not in d:
            d["set_ref"] = d.get("set_name") or d.get("game_set")

        if "base_price_lakhs" not in d:
            if d.get("base_price_override") not in (None, ""):
                d["base_price_lakhs"] = d["base_price_override"]
            elif d.get("base_price") not in (None, ""):
                d["base_price_lakhs"] = d["base_price"]

        # Build rich sim_stats automatically if phase-wise columns exist and sim_stats wasn't explicitly set
        stat_keys = (
            "bat_ovr",
            "bat_pp",
            "bat_mid",
            "bat_death",
            "bowl_ovr",
            "bowl_pp",
            "bowl_mid",
            "bowl_death",
            "ovr",
        )
        if d.get("sim_stats") in (None, "") and any(k in d and d[k] not in (None, "") for k in stat_keys):
            stats: dict[str, Any] = {}
            for k in stat_keys:
                if d.get(k) not in (None, ""):
                    stats[k] = int(d[k])
            if "bat_ovr" in stats:
                stats["bat"] = stats["bat_ovr"]
            if "bowl_ovr" in stats:
                stats["bowl"] = stats["bowl_ovr"]
            if d.get("batting_position") not in (None, ""):
                stats["batting_position"] = str(d["batting_position"]).strip()
            d["sim_stats"] = stats

        return d

    @field_validator("name", "country", "set_ref", mode="before")
    @classmethod
    def strip_text(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("Text field must be a non-empty string")
        return v.strip()

    @field_validator("external_id", "batting_position", mode="before")
    @classmethod
    def clean_optional_str(cls, v: Any) -> str | None:
        if v == "" or v is None:
            return None
        s = str(v).strip()
        return s or None

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError("Role must be a string")
        upper = v.strip().upper()
        mapped = ROLE_ALIASES.get(upper)
        if mapped is None:
            raise ValueError(f"Invalid role '{v}'. Must be one of {VALID_ROLES} or BA/B")
        return mapped

    @field_validator("is_overseas", mode="before")
    @classmethod
    def parse_bool(cls, v: Any) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            low = v.strip().lower()
            if low in ("true", "1", "yes", "y", "t"):
                return True
            if low in ("false", "0", "no", "n", "f"):
                return False
        raise ValueError(f"Invalid boolean for is_overseas: '{v}'")

    @field_validator("base_price_lakhs", mode="before")
    @classmethod
    def parse_player_base_price(cls, v: Any) -> int | None:
        return parse_price_to_lakhs(v, allow_rupees=True)

    @field_validator("ovr", "game_order", mode="before")
    @classmethod
    def empty_int_to_none(cls, v: Any) -> int | None:
        if v == "" or v is None:
            return None
        return int(v)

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
