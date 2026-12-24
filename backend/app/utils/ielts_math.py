from typing import Dict, Tuple

SECTIONS = ("Listening", "Reading", "Writing", "Speaking")


def round_ielts_band(raw_average: float) -> float:
    whole = int(raw_average)
    frac = raw_average - whole
    if frac < 0.25:
        return float(whole)
    if frac < 0.75:
        return float(whole) + 0.5
    return float(whole + 1)


def calculate_overall_band(listening: float, reading: float, writing: float, speaking: float) -> Tuple[float, float]:
    raw_avg = (listening + reading + writing + speaking) / 4.0
    return round_ielts_band(raw_avg), round(raw_avg, 2)


def validate_band_increment(value: float) -> bool:
    return 0.0 <= value <= 9.0 and abs((value * 2) - round(value * 2)) < 1e-6


def find_weakest_and_strongest(section_scores: Dict[str, float]) -> Tuple[str, str]:
    ordered = sorted(SECTIONS, key=lambda s: section_scores.get(s, 0.0))
    return ordered[0], ordered[-1]
