"""Room rules: the limits a host may choose and the franchises a player may pick.

Every check raises a 400 with a sentence the Lobby can show as-is.
"""

from fastapi import HTTPException, status

from app.core.config import settings


def _bad_request(message: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def _cr(lakhs: int) -> str:
    crores = lakhs / 100
    return f"₹{crores:g} Cr"


def normalise_franchise(team_name: str) -> str:
    """Return the franchise code for team_name, or raise if it is not one of the 10."""
    code = team_name.strip().upper()
    if code not in settings.FRANCHISE_CODES:
        allowed = ", ".join(settings.FRANCHISE_CODES)
        raise _bad_request(f"Pick one of the 10 franchises: {allowed}.")
    return code


def check_room_rules(
    *,
    starting_purse: int,
    min_squad_size: int,
    max_squad_size: int,
    max_overseas: int,
    default_bid_timer: int,
    lowest_base_price: int | None = None,
) -> None:
    s = settings
    if not s.MIN_STARTING_PURSE <= starting_purse <= s.MAX_STARTING_PURSE:
        raise _bad_request(
            f"Purse must be between {_cr(s.MIN_STARTING_PURSE)} and {_cr(s.MAX_STARTING_PURSE)}."
        )
    if starting_purse % s.STARTING_PURSE_STEP != 0:
        raise _bad_request(f"Purse must be in steps of {_cr(s.STARTING_PURSE_STEP)}.")
    if not s.MIN_MIN_SQUAD_SIZE <= min_squad_size <= s.MAX_MIN_SQUAD_SIZE:
        raise _bad_request(
            f"Min squad must be between {s.MIN_MIN_SQUAD_SIZE} and {s.MAX_MIN_SQUAD_SIZE} players."
        )
    if not min_squad_size <= max_squad_size <= s.MAX_MAX_SQUAD_SIZE:
        raise _bad_request(
            f"Max squad must be between the min squad ({min_squad_size}) "
            f"and {s.MAX_MAX_SQUAD_SIZE} players."
        )
    if not s.MIN_MAX_OVERSEAS <= max_overseas <= s.MAX_MAX_OVERSEAS:
        raise _bad_request(
            f"Max overseas must be between {s.MIN_MAX_OVERSEAS} and {s.MAX_MAX_OVERSEAS} players."
        )
    if max_overseas > max_squad_size:
        raise _bad_request("Max overseas cannot be more than the max squad.")
    if not s.MIN_BID_TIMER <= default_bid_timer <= s.MAX_BID_TIMER:
        raise _bad_request(
            f"Bid timer must be between {s.MIN_BID_TIMER} and {s.MAX_BID_TIMER} seconds."
        )
    if lowest_base_price is not None and starting_purse < min_squad_size * lowest_base_price:
        needed = min_squad_size * lowest_base_price
        raise _bad_request(
            f"Purse is too small to buy a {min_squad_size}-player squad at base price. "
            f"Set it to at least {_cr(needed)}."
        )
