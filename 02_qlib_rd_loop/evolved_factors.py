"""Optional bounded factor-evolution constants.

The canonical autonomous runner currently mutates
`01_autoresearch_vector/strategy_candidate.py`. This module reserves the second
approved evolution surface named by the research program; any future mutation
must remain confined to numeric constants inside this EVOLVE-BLOCK.
"""

# EVOLVE-BLOCK:START
MOMENTUM_LOOKBACK = 20
REVERSAL_LOOKBACK = 5
VOLATILITY_LOOKBACK = 20
FACTOR_MUTATION_INDEX = 0
# EVOLVE-BLOCK:END


def factor_parameters() -> dict[str, int]:
    return {
        "momentum_lookback": MOMENTUM_LOOKBACK,
        "reversal_lookback": REVERSAL_LOOKBACK,
        "volatility_lookback": VOLATILITY_LOOKBACK,
        "mutation_index": FACTOR_MUTATION_INDEX,
    }
