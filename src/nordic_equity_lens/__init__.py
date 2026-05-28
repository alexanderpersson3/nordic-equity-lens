"""nordic-equity-lens — Nordic-specific extensions for FinanceDatabase.

Built on top of FinanceDatabase (https://github.com/JerBouma/FinanceDatabase, MIT)
by Jeroen Bouma. This package adds:

* Nordic holding-company ownership tree (Investor AB, Industrivärden, Latour,
  Lundberg, Kinnevik, Aker, Schibsted, A.P. Møller Holding, Solidium et al.)
* Voting % vs capital % distinction (dual-class share structure)
* Integration helpers that hand off filtered universes to downstream
  cointegration / sentiment / scenario tools (Repos #2/#3/#4/#6 of the
  authoring portfolio)

Public API:

    holdings       — query the ownership tree (owners_of, portfolio_of, sphere)
    cli            — `nlens` command-line entry                       (next turn)

See README.md for scope and the FinanceDatabase attribution.
"""

__version__ = "0.1.0"
