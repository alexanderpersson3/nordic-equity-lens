# Nordic Equity Lens

> A Nordic-specific extension to [FinanceDatabase](https://github.com/JerBouma/FinanceDatabase).
> Adds the **holding-company ownership tree** that controls roughly 40% of
> OMXS30 market cap through dual-class voting structures — data nobody else
> aggregates cleanly, and that any serious Nordic stock-picker eventually
> rebuilds by hand.

![License](https://img.shields.io/badge/code-MIT-green)
![Status](https://img.shields.io/badge/status-MVP-blue)
![Built on](https://img.shields.io/badge/built_on-FinanceDatabase-blueviolet)

## Attribution

This project is built on top of and depends on
[**FinanceDatabase**](https://github.com/JerBouma/FinanceDatabase)
by [Jeroen Bouma](https://github.com/JerBouma), MIT-licensed.
FinanceDatabase provides the underlying universe of ~160K equities + ETFs +
funds + indices + cryptos with sector/industry/exchange/ISIN classification.
This package adds a Nordic-specific overlay; it does not replace any
FinanceDatabase functionality.

Install order matters: `pip install -e .` here pulls FinanceDatabase as
a regular pypi dependency. The package import is `import financedatabase`
unchanged.

## What this adds

| Capability | In FinanceDatabase | In this package |
|---|---|---|
| Equity universe by country/sector | yes | (reused via import) |
| ISIN / FIGI / CUSIP cross-reference | yes | (reused) |
| **Nordic holding-company ownership tree** | no | **yes** |
| **Voting % vs capital % per stake** | no | **yes** |
| **Sphere taxonomy (Wallenberg, Lundberg, ...)** | no | **yes** |
| Layered-control flag (Lundberg -> Industrivärden -> Volvo) | no | **yes** (documented in YAML notes) |
| Family-controlled filter for screens | no | **yes** |
| OMX index membership flags | no | (roadmap) |
| Live-data join helpers | no | (roadmap) |

## Data scope

The first release covers **10 holders** across the four major Nordic
markets, with ~50 listed stakes and ~150 ticker references:

| Country | Holders | Notable stakes covered |
|---|---|---|
| Sweden | Investor AB, Industrivärden, Latour, Lundbergföretagen, Kinnevik | Atlas Copco, ABB, SEB, Ericsson, SAAB, Volvo, Sandvik, Handelsbanken, Essity, SCA, Skanska, Assa Abloy, Sweco, Securitas, Holmen, Hufvudstaden, Indutrade, Tele2 |
| Norway | Aker ASA, Schibsted ASA | Aker BP, Aker Solutions, Aker Carbon Capture, Aker Horizons, Adevinta |
| Denmark | A.P. Møller Holding, Carlsbergfondet | A.P. Møller-Maersk, Carlsberg A/S |
| Finland | Solidium Oy | Stora Enso, Outokumpu, Sampo, Elisa, Nokia, Metso, Kemira |

Each stake carries `voting_pct`, `capital_pct`, `last_updated`, and
`source` (annual-report citation). Data lives in
`data/holding_companies.yaml` and is human-editable.

## Why this matters

Two facts about Swedish equities most non-Nordic analysts miss:

1. **Dual-class share structures are the rule, not the exception.** A
   shares typically carry 10x the voting rights of B shares. Investor AB
   owns 22.3% of Atlas Copco's *voting* rights with only 16.8% of
   *capital*. Carlsbergfondet owns 75% of Carlsberg's voting rights with
   only 30% of capital — making the company structurally takeover-proof.
2. **Layered control is everywhere.** Lundbergföretagen owns ~30% voting
   in Industrivärden, which in turn owns ~26% voting in Volvo. A single
   family effectively controls Volvo, Sandvik, Handelsbanken, Essity, SCA,
   Skanska, and Holmen — and that fact does not show up in any
   single-line ownership stat.

These structures dominate the activist-investor calculus (Cevian, EQT
public-equity, etc.), the M&A landscape (it is not enough to outbid the
free-float price — you need the controlling sphere on side), and the
voting-rights asymmetry that drives long-term Nordic equity returns. A
clean, machine-readable version of this data is what `nordic-equity-lens`
provides.

## Voting vs capital — a design choice for the user

`Stake.effective_control_pct` is the one-number summary of the control
story. Three reasonable interpretations:

| Interpretation | Carlsberg (75/30) reads as | Use case |
|---|---|---|
| `voting_pct` alone | 75 | Pure governance lens — who decides M&A |
| `capital_pct` alone | 30 | Pure economic lens — who absorbs cash flow |
| `max(voting_pct, capital_pct)` | 75 | Hedged default — bias toward whichever is higher |

The default is `max(...)` because it is the most defensible when you do
not know whether the downstream caller cares about governance or
economics. Override at the call site by reading `stake.voting_pct` or
`stake.capital_pct` directly when the choice matters.

## Quickstart

```bash
# install
python3.12 -m venv .venv && .venv/bin/pip install -e .

# tests (pure python, no network)
pytest

# query the API
python -c "
from nordic_equity_lens.holdings import Holdings

# Who controls Atlas Copco?
for s in Holdings.owners_of('ATCO-A.ST'):
    print(f'{s.voting_pct:5.1f}% voting / {s.capital_pct:5.1f}% capital - {s.notes}')

# What does Investor AB own?
for s in Holdings.portfolio_of('investor_ab'):
    print(f'  {s.company:35s} {s.voting_pct:5.1f}% voting')

# Family-controlled Nordic universe (>=20% voting)
print(Holdings.family_controlled_tickers(min_voting_pct=20))
"
```

## Integration with sibling repos

`nordic-equity-lens` is designed to feed downstream tools:

| Sibling repo | Integration |
|---|---|
| [relative-value-lab](https://github.com/alexanderpersson3/relative-value-lab) | Use `family_controlled_tickers()` to filter the cointegration universe — family-controlled names trade differently because of the voting-rights overhang |
| [nordic-deal-sourcing-graph](https://github.com/alexanderpersson3/nordic-deal-sourcing-graph) | Cross-reference TED-procurement-momentum suppliers against the sphere taxonomy — Latour-controlled Sweco winning Stockholm contracts means something different than an independent winning the same contracts |
| [private-credit-early-warning](https://github.com/alexanderpersson3/private-credit-early-warning) | Family-controlled issuers often have different credit dynamics; the sphere overlay informs the watchlist |
| [family-office-intelligence](https://github.com/alexanderpersson3/family-office-intelligence) | Look-through into Nordic ETFs — a non-trivial fraction of OMXS30 ETFs' AUM is in dual-class names where the rights-vs-capital split affects effective exposure |

## Data freshness

Ownership stakes shift each quarter. The YAML file documents
`last_updated` and `source` on every entry, but **this is a research
baseline, not a real-time feed**. Before any trading decision,
cross-reference:

- The holder's most recent annual report
- Finansinspektionen's [insynsregister](https://www.fi.se/en/our-registers/insider-registry/) (Swedish insider disclosures)
- The target company's major-shareholders list (usually in the annual report's corporate-governance section)

A roadmap item is an automated freshness checker that scrapes the
relevant annual reports and flags stale entries — contributions welcome.

## Risks and limitations

- **Subjective sphere assignment.** Calling Industrivärden the "Handelsbanken sphere" is a historical convention; the actual controlling shareholder is Lundbergföretagen. The data records both relationships; the `sphere` field is the most-commonly-cited label.
- **No private holdings.** Patricia Industries (Investor's unlisted subsidiaries: Mölnlycke, Permobil, Sarnova, Atlas Antibodies, etc.) is omitted because there are no listed tickers to attach.
- **Voting-vs-capital is point-in-time.** Share buybacks, conversions (A -> B), and dual-class restructurings shift the numbers between annual reports.
- **Schibsted / Adevinta is in flux.** The 2024 take-private materially changed Schibsted's listed-stake portfolio.
- **No edges between holders.** Lundberg -> Industrivärden -> Volvo is currently flattened into two top-level entries. A graph representation that supports multi-hop queries is the next-iteration item.

## Roadmap

1. **OMX index-membership flags** — OMXS30, OMXC25, OBX25, OMXH25 constituents joined into the YAML
2. **Graph edges** — represent Lundberg -> Industrivärden -> Volvo as a 2-hop chain queryable via `effective_control_through(holder, target)`
3. **Live-data enrichment helpers** — `lens.enrich(tickers, source='yfinance')` joining current prices
4. **Annual-report freshness checker** — scrape ownership disclosures and flag stale YAML entries
5. **Wider coverage** — Lundin family, Norway's family-controlled mid-caps, Danish foundations beyond Carlsberg
6. **Integration helpers for the sibling repos** above

## License

MIT (this package).

This project's source code is original work (c) 2026 Alexander Persson
and is licensed under the MIT License (see [LICENSE](LICENSE)).

The holding-company ownership data in `data/holding_companies.yaml` is
compiled from publicly disclosed annual reports and regulatory filings;
each entry cites its source. The data itself is not copyrightable, but
the curation, schema, and aggregation effort is reflected in the MIT
license terms above.

The runtime dependency [FinanceDatabase](https://github.com/JerBouma/FinanceDatabase)
by Jeroen Bouma is also MIT-licensed and ships under its own copyright
notice via pypi.
