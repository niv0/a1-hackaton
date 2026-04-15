import hashlib
from dataclasses import dataclass


@dataclass
class AvailabilityResult:
    address: str
    is_available: bool
    max_speed_mbit: int
    technology: str
    fixed_line_available: bool
    lte_5g_available: bool


# Speed tiers available via fixed line (Glasfaser/Kabel)
_FIXED_SPEED_TIERS = [50, 100, 200, 500, 1000]


def check_internet_availability(address: str) -> AvailabilityResult:
    """
    Simulate an internet availability check for a given address.

    Uses a deterministic hash of the (normalised) address so the same address
    always returns the same result, enabling consistent demo/testing behaviour.
    """
    normalised = address.strip().lower()
    hash_int = int(hashlib.md5(normalised.encode()).hexdigest(), 16)

    # 10 % of addresses have no fixed-line coverage (hash ends in 0)
    no_fixed_line = (hash_int % 10) == 0

    if no_fixed_line:
        return AvailabilityResult(
            address=address,
            is_available=True,
            max_speed_mbit=0,
            technology="Kein Festnetz verfügbar",
            fixed_line_available=False,
            lte_5g_available=True,
        )

    speed_index = hash_int % len(_FIXED_SPEED_TIERS)
    max_speed = _FIXED_SPEED_TIERS[speed_index]
    technology = "Glasfaser" if max_speed >= 200 else "Kabelnetz"

    return AvailabilityResult(
        address=address,
        is_available=True,
        max_speed_mbit=max_speed,
        technology=technology,
        fixed_line_available=True,
        lte_5g_available=True,
    )


def recommend_product_key(persons: int, availability: AvailabilityResult) -> str:
    """
    Determine which product to recommend based on household size and availability.

    Rule: 1 person → 50 Mbit/s needed.
    - fixed line covers the need → A1 SL Fixed
    - fixed line unavailable or too slow → A1 Cube
    """
    needed_mbit = persons * 50

    if availability.fixed_line_available and availability.max_speed_mbit >= needed_mbit:
        return "sl_fixed"
    return "cube"
