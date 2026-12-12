from app.modules.auction.engine import (
    AuctionRules,
    BidderSnapshot,
    BlockPlayerSnapshot,
    check_fast_forward_outcome,
    compute_max_allowed_bid,
    compute_required_next_bid,
    next_bid_increment,
    validate_bid,
)


def test_increment_slabs_and_opening_bid():
    assert compute_required_next_bid(20, None) == 20
    assert compute_required_next_bid(200, None) == 200

    assert next_bid_increment(20) == 5
    assert next_bid_increment(95) == 5
    assert next_bid_increment(100) == 10
    assert next_bid_increment(190) == 10
    assert next_bid_increment(200) == 20
    assert next_bid_increment(480) == 20
    assert next_bid_increment(500) == 25
    assert next_bid_increment(1200) == 25


def test_purse_reserve_formula_and_stale_bid_guard():
    # min_squad=5, bought=1, lowest_base=20 -> reserve (5-1-1)*20 = 60
    # remaining_purse=200 -> max_allowed = 140
    max_allowed = compute_max_allowed_bid(
        remaining_purse=200,
        min_squad_size=5,
        players_bought_count=1,
        lowest_set_base_price=20,
    )
    assert max_allowed == 140

    rules = AuctionRules(
        starting_purse=1000,
        min_squad_size=5,
        max_squad_size=8,
        max_overseas=2,
        default_bid_timer=20,
        lowest_set_base_price=20,
    )
    player = BlockPlayerSnapshot(
        room_player_id=1,
        player_id=10,
        name="Test Player",
        is_overseas=False,
        effective_base_price=100,
    )
    p1 = BidderSnapshot(
        participant_id=1,
        team_name="Team A",
        remaining_purse=200,
        players_bought_count=1,
        overseas_bought_count=0,
    )

    # Stale bid rejected
    stale = validate_bid(
        is_block_active=True,
        participant=p1,
        player=player,
        rules=rules,
        current_bid=140,
        highest_bidder_participant_id=2,
        passed_participant_ids=set(),
        expected_amount=140,
    )
    assert not stale.ok
    assert "Stale bid" in stale.error

    # Next bid is 150 > max_allowed 140 -> rejected by purse reserve
    over_reserve = validate_bid(
        is_block_active=True,
        participant=p1,
        player=player,
        rules=rules,
        current_bid=140,
        highest_bidder_participant_id=2,
        passed_participant_ids=set(),
        expected_amount=150,
    )
    assert not over_reserve.ok
    assert "purse reserve" in over_reserve.error

    # Current bid 130 -> next 140 == max_allowed 140 -> accepted!
    exact = validate_bid(
        is_block_active=True,
        participant=p1,
        player=player,
        rules=rules,
        current_bid=130,
        highest_bidder_participant_id=2,
        passed_participant_ids=set(),
        expected_amount=140,
    )
    assert exact.ok
    assert exact.accepted_amount == 140


def test_overseas_cap_and_fast_forward():
    rules = AuctionRules(
        starting_purse=1000,
        min_squad_size=2,
        max_squad_size=5,
        max_overseas=1,
        default_bid_timer=20,
        lowest_set_base_price=20,
    )
    os_player = BlockPlayerSnapshot(
        room_player_id=1,
        player_id=10,
        name="Overseas Star",
        is_overseas=True,
        effective_base_price=200,
    )
    p1 = BidderSnapshot(1, "T1", 800, 1, 0)
    p2 = BidderSnapshot(2, "T2", 800, 1, 1)  # Already at overseas cap

    # P2 cannot bid on overseas player
    res = validate_bid(
        is_block_active=True,
        participant=p2,
        player=os_player,
        rules=rules,
        current_bid=200,
        highest_bidder_participant_id=1,
        passed_participant_ids=set(),
        expected_amount=220,
    )
    assert not res.ok
    assert "overseas" in res.error.lower()

    # Since P1 is highest bidder and P2 hit overseas cap, fast-forward immediately awards SOLD
    outcome = check_fast_forward_outcome(
        participants=[p1, p2],
        player=os_player,
        rules=rules,
        current_bid=200,
        highest_bidder_participant_id=1,
        passed_participant_ids=set(),
    )
    assert outcome == "SOLD"
