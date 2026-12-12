from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class AuctionRules:
    """Immutable room rules used by the pure bidding engine."""

    starting_purse: int
    min_squad_size: int
    max_squad_size: int
    max_overseas: int
    default_bid_timer: int
    lowest_set_base_price: int


@dataclass(frozen=True)
class BidderSnapshot:
    """Participant state snapshot for pure rule validation."""

    participant_id: int
    team_name: str
    remaining_purse: int
    players_bought_count: int
    overseas_bought_count: int


@dataclass(frozen=True)
class BlockPlayerSnapshot:
    """Current player-on-block state snapshot."""

    room_player_id: int
    player_id: int
    name: str
    is_overseas: bool
    effective_base_price: int


@dataclass(frozen=True)
class BidValidationResult:
    ok: bool
    accepted_amount: int | None = None
    error: str | None = None


def next_bid_increment(current_bid: int) -> int:
    """Return the IPL increment slab (in Lakhs) for the given current bid."""
    if current_bid < 100:
        return 5
    if current_bid < 200:
        return 10
    if current_bid < 500:
        return 20
    return 25


def compute_required_next_bid(effective_base_price: int, current_bid: int | None) -> int:
    """Compute the exact required amount for the next valid bid."""
    if current_bid is None:
        return effective_base_price
    return current_bid + next_bid_increment(current_bid)


def compute_max_allowed_bid(
    remaining_purse: int,
    min_squad_size: int,
    players_bought_count: int,
    lowest_set_base_price: int,
) -> int:
    """Compute max allowed bid preserving enough purse to complete minimum squad size."""
    slots_to_reserve = max(0, min_squad_size - players_bought_count - 1)
    reserved = slots_to_reserve * lowest_set_base_price
    return remaining_purse - reserved


def can_participant_place_bid(
    participant: BidderSnapshot,
    player: BlockPlayerSnapshot,
    rules: AuctionRules,
    required_next_bid: int,
    highest_bidder_participant_id: int | None,
    passed_participant_ids: set[int],
) -> tuple[bool, str | None]:
    """Check whether a participant is eligible to place the next required bid."""
    if participant.participant_id == highest_bidder_participant_id:
        return False, "You are already the highest bidder"

    if participant.participant_id in passed_participant_ids:
        return False, "You have already passed on this player"

    if participant.players_bought_count >= rules.max_squad_size:
        return False, "Maximum squad size reached"

    if player.is_overseas and participant.overseas_bought_count >= rules.max_overseas:
        return False, "Maximum overseas player limit reached"

    max_allowed = compute_max_allowed_bid(
        remaining_purse=participant.remaining_purse,
        min_squad_size=rules.min_squad_size,
        players_bought_count=participant.players_bought_count,
        lowest_set_base_price=rules.lowest_set_base_price,
    )
    if required_next_bid > participant.remaining_purse:
        return False, "Insufficient remaining purse"
    if required_next_bid > max_allowed:
        return (
            False,
            f"Bid exceeds purse reserve limit (max allowed: {max_allowed}L)",
        )

    return True, None


def validate_bid(
    is_block_active: bool,
    participant: BidderSnapshot | None,
    player: BlockPlayerSnapshot | None,
    rules: AuctionRules,
    current_bid: int | None,
    highest_bidder_participant_id: int | None,
    passed_participant_ids: set[int],
    expected_amount: int,
) -> BidValidationResult:
    """Validate an incoming PLACE_BID against all IPL auction rules and stale-bid guard."""
    if not is_block_active or player is None:
        return BidValidationResult(ok=False, error="No active player on the block")

    if participant is None:
        return BidValidationResult(ok=False, error="User is not a participant in this room")

    required_next_bid = compute_required_next_bid(player.effective_base_price, current_bid)

    if participant.participant_id == highest_bidder_participant_id:
        return BidValidationResult(ok=False, error="You are already the highest bidder")

    if participant.participant_id in passed_participant_ids:
        return BidValidationResult(ok=False, error="You have already passed on this player")

    if expected_amount != required_next_bid:
        return BidValidationResult(
            ok=False,
            error=f"Stale bid rejected: required bid is {required_next_bid}L, received {expected_amount}L",
        )

    eligible, reason = can_participant_place_bid(
        participant=participant,
        player=player,
        rules=rules,
        required_next_bid=required_next_bid,
        highest_bidder_participant_id=highest_bidder_participant_id,
        passed_participant_ids=passed_participant_ids,
    )
    if not eligible:
        return BidValidationResult(ok=False, error=reason)

    return BidValidationResult(ok=True, accepted_amount=required_next_bid)


def validate_pass(
    is_block_active: bool,
    participant: BidderSnapshot | None,
    highest_bidder_participant_id: int | None,
    passed_participant_ids: set[int],
) -> tuple[bool, str | None]:
    """Validate an incoming PASS_PLAYER event."""
    if not is_block_active:
        return False, "No active player on the block"
    if participant is None:
        return False, "User is not a participant in this room"
    if participant.participant_id == highest_bidder_participant_id:
        return False, "Highest bidder cannot pass"
    if participant.participant_id in passed_participant_ids:
        return False, "You have already passed on this player"
    return True, None


def check_fast_forward_outcome(
    participants: list[BidderSnapshot],
    player: BlockPlayerSnapshot,
    rules: AuctionRules,
    current_bid: int | None,
    highest_bidder_participant_id: int | None,
    passed_participant_ids: set[int],
) -> Literal["SOLD", "UNSOLD"] | None:
    """Return SOLD/UNSOLD immediately if no other eligible bidder can place the next bid."""
    required_next_bid = compute_required_next_bid(player.effective_base_price, current_bid)

    for p in participants:
        if p.participant_id == highest_bidder_participant_id:
            continue
        eligible, _ = can_participant_place_bid(
            participant=p,
            player=player,
            rules=rules,
            required_next_bid=required_next_bid,
            highest_bidder_participant_id=highest_bidder_participant_id,
            passed_participant_ids=passed_participant_ids,
        )
        if eligible:
            return None

    if highest_bidder_participant_id is not None:
        return "SOLD"
    return "UNSOLD"
