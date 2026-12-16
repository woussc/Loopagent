"""Evolvable parameter candidate for the frozen Loopagent execution evaluator.

Only numeric constant assignments inside the EVOLVE-BLOCK are accepted by the
autonomous runner. The block is data, not executable research logic, so hostile
review can validate every mutation deterministically.
"""

# EVOLVE-BLOCK:START
LOOKBACK = 20
VOLATILITY_LOOKBACK = 20
TARGET_VOLATILITY = 0.12
MAX_WEIGHT = 0.95
BASE_DEAD_BAND = 0.06
MUTATION_INDEX = 0
# EVOLVE-BLOCK:END


def candidate_parameters() -> dict[str, float | int]:
    return {
        "lookback": LOOKBACK,
        "volatility_lookback": VOLATILITY_LOOKBACK,
        "target_volatility": TARGET_VOLATILITY,
        "max_weight": MAX_WEIGHT,
        "dead_band": BASE_DEAD_BAND,
        "mutation_index": MUTATION_INDEX,
    }
