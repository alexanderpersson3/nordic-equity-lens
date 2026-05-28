"""Query the Nordic holding-company ownership tree.

Data lives in ``data/holding_companies.yaml`` and is loaded into pydantic
models on import. The public API answers three primary questions:

* **Who owns X?** ``Holdings.owners_of(ticker)`` — returns every holding
  company that has a stake in the given listed company.
* **What does X own?** ``Holdings.portfolio_of(holder_id_or_ticker)`` —
  returns every listed stake for a given holder.
* **What's in sphere X?** ``Holdings.sphere(sphere_name)`` — returns
  every holder within a named control sphere (Wallenberg, Lundberg, etc.).

The voting % vs capital % distinction is preserved on every Stake. The
"what's the actual control story" interpretation is left to the caller
via ``Stake.effective_control_pct`` — see the docstring on that property
for the design choice you (the user) get to make.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List, Literal, Optional

import yaml
from pydantic import BaseModel, Field, field_validator


HolderType = Literal[
    "investment_company",
    "holding_company",
    "family_office",
    "state",
    "foundation",
]


class Stake(BaseModel):
    """One listed stake held by a holder."""

    company: str
    tickers: List[str] = Field(default_factory=list)
    sector: str
    voting_pct: float = Field(..., ge=0, le=100)
    capital_pct: float = Field(..., ge=0, le=100)
    last_updated: str
    source: str
    notes: Optional[str] = None

    @field_validator("last_updated", mode="before")
    @classmethod
    def _coerce_date_to_iso_str(cls, v):
        """YAML parses ``2024-12-31`` as datetime.date; coerce to ISO string."""
        if hasattr(v, "isoformat"):
            return v.isoformat()
        return v

    @property
    def effective_control_pct(self) -> float:
        """Single number summarising the real control story.

        DESIGN CHOICE — see the README's 'Voting vs capital' section.
        Three reasonable interpretations:

          (a) ``voting_pct`` alone — pure governance lens. A 75/30 stake
              (Carlsbergfondet) reads as 75%. Captures who decides M&A
              and board composition.
          (b) ``capital_pct`` alone — pure economic lens. Same 75/30
              stake reads as 30%. Captures who absorbs the cash flow.
          (c) ``max(voting_pct, capital_pct)`` — bias toward whichever
              is higher. The 75/30 stake reads as 75%; a 5/12 stake
              reads as 12%. Hedges between governance and economic.

        The default below is (c) because it's the most defensible when
        you don't know whether the downstream caller cares about
        governance or economics. If you want a different default,
        override at the call site by reading ``voting_pct`` or
        ``capital_pct`` directly.
        """
        return max(self.voting_pct, self.capital_pct)


class Holder(BaseModel):
    """A holding company / family office / state vehicle / foundation."""

    id: str
    name: str
    ticker: Optional[str] = None
    country: str
    sphere: str
    type: HolderType
    description: str
    stakes: List[Stake] = Field(default_factory=list)

    @property
    def total_voting_pct_across_portfolio(self) -> float:
        """Sum of voting % across all listed stakes — a crude 'reach'
        measure. Not a portfolio weight (the holders' own holdings differ
        in market cap)."""
        return sum(s.voting_pct for s in self.stakes)


class _Database(BaseModel):
    holding_companies: List[Holder]


# ---------------------------------------------------------------------------
# Load + query
# ---------------------------------------------------------------------------


DEFAULT_DATA_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "holding_companies.yaml"
)


@lru_cache(maxsize=4)
def _load(data_path: Optional[str] = None) -> _Database:
    path = Path(data_path) if data_path else DEFAULT_DATA_PATH
    if not path.exists():
        raise FileNotFoundError(f"Holding-company data not found at {path}")
    raw = yaml.safe_load(path.read_text())
    return _Database.model_validate(raw)


class Holdings:
    """Static-method query interface over the holding-company tree."""

    @staticmethod
    def all_holders(data_path: Optional[str] = None) -> List[Holder]:
        """Every holder in the dataset, in source order."""
        return list(_load(data_path).holding_companies)

    @staticmethod
    def by_id(holder_id: str, data_path: Optional[str] = None) -> Holder:
        """Look up a single holder by its slug id (e.g. 'investor_ab').

        Raises KeyError if unknown.
        """
        for h in _load(data_path).holding_companies:
            if h.id == holder_id:
                return h
        raise KeyError(f"Unknown holder id: {holder_id!r}")

    @staticmethod
    def owners_of(ticker: str, data_path: Optional[str] = None) -> List[Stake]:
        """Return every Stake whose ``tickers`` list contains ``ticker``.

        Matches are case-sensitive. The same company may appear in multiple
        holders' portfolios (e.g., Ericsson is held by both Investor AB
        and Industrivärden).
        """
        out: List[Stake] = []
        for h in _load(data_path).holding_companies:
            for s in h.stakes:
                if ticker in s.tickers:
                    enriched = s.model_copy(update={
                        "notes": f"[held by {h.name}] {s.notes or ''}".strip(),
                    })
                    out.append(enriched)
        return out

    @staticmethod
    def portfolio_of(
        holder_id_or_ticker: str,
        data_path: Optional[str] = None,
    ) -> List[Stake]:
        """Return every Stake for a holder, looked up by id or by ticker."""
        for h in _load(data_path).holding_companies:
            if h.id == holder_id_or_ticker or h.ticker == holder_id_or_ticker:
                return list(h.stakes)
        raise KeyError(f"Unknown holder id or ticker: {holder_id_or_ticker!r}")

    @staticmethod
    def sphere(sphere_name: str, data_path: Optional[str] = None) -> List[Holder]:
        """Every holder in the named control sphere."""
        return [
            h for h in _load(data_path).holding_companies
            if h.sphere.lower() == sphere_name.lower()
        ]

    @staticmethod
    def family_controlled_tickers(
        min_voting_pct: float = 20.0,
        data_path: Optional[str] = None,
    ) -> List[str]:
        """Tickers where ANY holder has voting >= ``min_voting_pct``.

        Useful for filtering 'family-controlled' names out of (or into) a
        screen. 20% is a defensible default — Sweden's mandatory-bid
        threshold under takeover rules.
        """
        out: set[str] = set()
        for h in _load(data_path).holding_companies:
            for s in h.stakes:
                if s.voting_pct >= min_voting_pct:
                    out.update(s.tickers)
        return sorted(out)
