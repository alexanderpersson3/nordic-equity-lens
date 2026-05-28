"""Tests for the holding-company query API + data integrity."""

from __future__ import annotations

import pytest

from nordic_equity_lens.holdings import Holder, Holdings, Stake


# ---------------------------------------------------------------------------
# Data-integrity tests — guard the YAML against silent regressions
# ---------------------------------------------------------------------------


def test_dataset_loads_at_least_ten_holders():
    holders = Holdings.all_holders()
    assert len(holders) >= 10, f"Expected >=10 holders, got {len(holders)}"


def test_every_holder_has_at_least_one_stake():
    for h in Holdings.all_holders():
        assert h.stakes, f"Holder {h.id!r} has no stakes"


def test_all_holders_have_valid_country():
    nordic = {"Sweden", "Norway", "Denmark", "Finland", "Iceland"}
    for h in Holdings.all_holders():
        assert h.country in nordic, f"{h.id}: country {h.country!r} not Nordic"


def test_voting_and_capital_pct_within_bounds():
    """0 <= pct <= 100 for every stake, both voting and capital."""
    for h in Holdings.all_holders():
        for s in h.stakes:
            assert 0 <= s.voting_pct <= 100, f"{h.id}/{s.company}: voting={s.voting_pct}"
            assert 0 <= s.capital_pct <= 100, f"{h.id}/{s.company}: capital={s.capital_pct}"


def test_every_stake_has_a_source_citation():
    """Every numerical entry must cite where it came from."""
    for h in Holdings.all_holders():
        for s in h.stakes:
            assert s.source, f"{h.id}/{s.company}: missing source"
            assert s.last_updated, f"{h.id}/{s.company}: missing last_updated"


def test_holder_ids_are_unique():
    ids = [h.id for h in Holdings.all_holders()]
    assert len(ids) == len(set(ids)), f"Duplicate ids: {ids}"


# ---------------------------------------------------------------------------
# Query API — the public surface
# ---------------------------------------------------------------------------


def test_by_id_returns_correct_holder():
    h = Holdings.by_id("investor_ab")
    assert isinstance(h, Holder)
    assert h.name == "Investor AB"
    assert h.sphere == "Wallenberg"


def test_by_id_raises_on_unknown():
    with pytest.raises(KeyError, match="unknown_holder"):
        Holdings.by_id("unknown_holder")


def test_owners_of_atlas_copco_includes_investor_ab():
    owners = Holdings.owners_of("ATCO-A.ST")
    assert len(owners) >= 1
    assert any("Investor AB" in (s.notes or "") for s in owners)


def test_owners_of_ericsson_returns_multiple_holders():
    """Ericsson is co-controlled by Investor AB and Industrivarden -- a
    classic Swedish dual-sphere arrangement worth testing."""
    owners = Holdings.owners_of("ERIC-A.ST")
    assert len(owners) >= 2
    notes = " | ".join((s.notes or "") for s in owners)
    assert "Investor AB" in notes
    assert "Industriv" in notes  # matches both Industrivärden spellings


def test_owners_of_unknown_ticker_returns_empty():
    assert Holdings.owners_of("FAKE-NONEXISTENT.ST") == []


def test_portfolio_of_returns_stakes_for_known_holder():
    portfolio = Holdings.portfolio_of("investor_ab")
    assert len(portfolio) >= 5
    companies = {s.company for s in portfolio}
    assert "Atlas Copco AB" in companies
    assert "SEB - Skandinaviska Enskilda Banken" in companies


def test_portfolio_of_works_with_ticker_lookup_too():
    """The function accepts either an id OR a holder's own ticker."""
    by_ticker = Holdings.portfolio_of("INVE-B.ST")
    by_id = Holdings.portfolio_of("investor_ab")
    assert by_ticker == by_id


def test_sphere_wallenberg_contains_investor_ab():
    holders = Holdings.sphere("Wallenberg")
    ids = [h.id for h in holders]
    assert "investor_ab" in ids


def test_sphere_lookup_is_case_insensitive():
    upper = Holdings.sphere("WALLENBERG")
    lower = Holdings.sphere("wallenberg")
    assert [h.id for h in upper] == [h.id for h in lower]


# ---------------------------------------------------------------------------
# The voting/capital distinction — central to the dataset's value
# ---------------------------------------------------------------------------


def test_carlsberg_demonstrates_voting_capital_gap():
    """Carlsbergfondet's stake in Carlsberg A/S has the largest dual-class
    gap in the dataset (75% voting vs 30% capital). Pin it so we notice
    if the data drifts away from documenting this case."""
    owners = Holdings.owners_of("CARL-B.CO")
    assert len(owners) == 1
    stake = owners[0]
    assert stake.voting_pct > stake.capital_pct
    assert stake.voting_pct - stake.capital_pct > 30  # 75 - 30 = 45


def test_effective_control_pct_max_default_for_high_voting():
    """Default effective_control_pct = max(voting, capital).
    For Carlsbergfondet's 75/30 stake, max is 75."""
    owners = Holdings.owners_of("CARL-B.CO")
    assert owners[0].effective_control_pct == max(
        owners[0].voting_pct, owners[0].capital_pct
    )


def test_effective_control_pct_returns_higher_of_two():
    s = Stake(
        company="Test", tickers=["TST"], sector="Industrials",
        voting_pct=22.0, capital_pct=10.0,
        last_updated="2024-12-31", source="test",
    )
    assert s.effective_control_pct == 22.0


# ---------------------------------------------------------------------------
# family_controlled_tickers — the screen-filter use case
# ---------------------------------------------------------------------------


def test_family_controlled_default_returns_nonempty():
    """Default min_voting_pct=20 should return a meaningful Nordic universe."""
    tickers = Holdings.family_controlled_tickers()
    assert len(tickers) >= 10


def test_family_controlled_higher_threshold_narrower():
    at_20 = Holdings.family_controlled_tickers(min_voting_pct=20.0)
    at_50 = Holdings.family_controlled_tickers(min_voting_pct=50.0)
    assert set(at_50).issubset(set(at_20))
    assert len(at_50) <= len(at_20)


def test_family_controlled_carlsberg_in_high_voting_set():
    """Carlsberg's 75% voting -> must be in the >=50% set."""
    high = Holdings.family_controlled_tickers(min_voting_pct=50.0)
    assert "CARL-A.CO" in high or "CARL-B.CO" in high


# ---------------------------------------------------------------------------
# Pydantic validation — the schema enforces what we promised
# ---------------------------------------------------------------------------


def test_pydantic_rejects_negative_pct():
    with pytest.raises(Exception):
        Stake(
            company="X", tickers=["X.ST"], sector="Industrials",
            voting_pct=-1.0, capital_pct=10.0,
            last_updated="2024-12-31", source="test",
        )


def test_pydantic_rejects_pct_over_100():
    with pytest.raises(Exception):
        Stake(
            company="X", tickers=["X.ST"], sector="Industrials",
            voting_pct=150.0, capital_pct=10.0,
            last_updated="2024-12-31", source="test",
        )
