"""Deterministic engineering calculations.

Pure functions only: no I/O, no model calls, no randomness. Every result
reports its formula, units, and assumptions so answers stay honest and
testable (project specification section 13 and 18).
"""
from __future__ import annotations

import math
import re

MAINS_SAFETY_THRESHOLD_V = 50.0

E24_SERIES = (
    1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0,
    3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1,
)

SI_PREFIXES = {
    "g": 1e9, "meg": 1e6, "M": 1e6, "k": 1e3,
    "m": 1e-3, "u": 1e-6, "µ": 1e-6, "n": 1e-9, "p": 1e-12,
}

_NUMBER_PREFIX = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(meg|[gMkmuµnp])?\s*$")


def parse_si_value(text: str) -> float:
    """Parse values like '4.7k', '100u', '2M', '20m' into base units."""
    match = _NUMBER_PREFIX.match(str(text).strip())
    if not match:
        raise ValueError(f"Cannot parse value: {text!r}")
    value = float(match.group(1))
    prefix = match.group(2)
    return value * SI_PREFIXES.get(prefix, 1.0)


def nearest_e24(value: float) -> float:
    """Nearest standard E24 resistor value."""
    if value <= 0:
        raise ValueError("Value must be positive")
    decade = math.floor(math.log10(value))
    candidates = [b * 10 ** d for d in (decade - 1, decade, decade + 1) for b in E24_SERIES]
    # Round away binary float noise (e.g. 5.1 * 10**2 == 510.00000000000006).
    return round(min(candidates, key=lambda c: abs(c - value)), 9)


def _safety_note(*voltages: float) -> str | None:
    if any(v >= MAINS_SAFETY_THRESHOLD_V for v in voltages if v is not None):
        return ("Hazardous voltage (>= 50 V). Treat as mains-class: insulate, "
                "fuse, discharge capacitors, and verify with a meter before touching.")
    return None


def _result(tool: str, formula: str, inputs: dict, outputs: dict,
            assumptions: list[str] | None = None, safety: str | None = None) -> dict:
    return {
        "tool": tool,
        "formula": formula,
        "inputs": inputs,
        "outputs": outputs,
        "assumptions": assumptions or [],
        "safety": safety,
    }


def ohms_law(voltage: float | None = None, current: float | None = None,
             resistance: float | None = None, power: float | None = None) -> dict:
    """Solve V, I, R, P from any two known quantities."""
    known = {"voltage": voltage, "current": current, "resistance": resistance, "power": power}
    supplied = {k: v for k, v in known.items() if v is not None}
    if len(supplied) < 2:
        raise ValueError("Provide at least two of voltage, current, resistance, power.")
    if any(v <= 0 for v in supplied.values()):
        raise ValueError("Values must be positive.")
    v, i, r, p = voltage, current, resistance, power
    if v is None:
        if i is not None and r is not None: v = i * r
        elif p is not None and i is not None: v = p / i
        else: v = math.sqrt(p * r)
    if i is None:
        if r is not None: i = v / r
        elif p is not None: i = p / v
        else: i = p / r  # unreachable but keeps logic explicit
    if r is None:
        if p is not None and i is not None: r = p / (i * i)
        elif p is not None: r = (v * v) / p
        else: r = v / i
    if p is None:
        p = v * i
    return _result(
        "ohms_law", "V = I x R,  P = V x I",
        inputs=supplied,
        outputs={"voltage_v": round(v, 6), "current_a": round(i, 6),
                 "resistance_ohm": round(r, 6), "power_w": round(p, 6)},
        safety=_safety_note(v),
    )


def series_resistance(resistances: list[float]) -> dict:
    if len(resistances) < 2:
        raise ValueError("Provide at least two resistors.")
    if any(r <= 0 for r in resistances):
        raise ValueError("Resistances must be positive.")
    total = sum(resistances)
    return _result("series_resistance", "R_total = R1 + R2 + ... + Rn",
                   inputs={"resistances_ohm": resistances},
                   outputs={"total_resistance_ohm": round(total, 6)})


def parallel_resistance(resistances: list[float]) -> dict:
    if len(resistances) < 2:
        raise ValueError("Provide at least two resistors.")
    if any(r <= 0 for r in resistances):
        raise ValueError("Resistances must be positive.")
    total = 1.0 / sum(1.0 / r for r in resistances)
    return _result("parallel_resistance", "1/R_total = 1/R1 + 1/R2 + ... + 1/Rn",
                   inputs={"resistances_ohm": resistances},
                   outputs={"total_resistance_ohm": round(total, 6)})


def voltage_divider(vin: float, r1: float, r2: float) -> dict:
    if vin <= 0 or r1 <= 0 or r2 <= 0:
        raise ValueError("vin, r1, and r2 must be positive.")
    vout = vin * r2 / (r1 + r2)
    current = vin / (r1 + r2)
    return _result(
        "voltage_divider", "Vout = Vin x R2 / (R1 + R2)",
        inputs={"vin_v": vin, "r1_ohm": r1, "r2_ohm": r2},
        outputs={"vout_v": round(vout, 6), "current_a": round(current, 6),
                 "r1_power_w": round(current * current * r1, 6),
                 "r2_power_w": round(current * current * r2, 6)},
        assumptions=["Unloaded output: any load on Vout appears in parallel with R2 "
                     "and lowers the output voltage."],
        safety=_safety_note(vin),
    )


def led_resistor(supply_voltage: float, forward_voltage: float = 2.0,
                 forward_current: float = 0.020) -> dict:
    if supply_voltage <= 0 or forward_voltage <= 0 or forward_current <= 0:
        raise ValueError("Voltages and current must be positive.")
    if forward_voltage >= supply_voltage:
        raise ValueError("LED forward voltage must be below the supply voltage.")
    resistance = (supply_voltage - forward_voltage) / forward_current
    power = (supply_voltage - forward_voltage) * forward_current
    standard = nearest_e24(resistance)
    standard_power = (supply_voltage - forward_voltage) ** 2 / standard
    assumptions = []
    if forward_voltage == 2.0:
        assumptions.append("Default forward voltage 2.0 V (typical red LED). "
                           "Check the datasheet: white/blue LEDs are usually 3.0-3.4 V.")
    if forward_current == 0.020:
        assumptions.append("Default forward current 20 mA. Many indicator LEDs are "
                           "happier at 5-10 mA.")
    assumptions.append(f"Nearest E24 standard value {standard:g} ohm; always round up "
                       "rather than down to protect the LED.")
    assumptions.append(f"Resistor power {power*1000:.1f} mW at the exact value; a 0.25 W "
                       "part is ample unless stated otherwise.")
    return _result(
        "led_resistor", "R = (Vsupply - Vf) / If",
        inputs={"supply_voltage_v": supply_voltage, "forward_voltage_v": forward_voltage,
                "forward_current_a": forward_current},
        outputs={"resistance_ohm": round(resistance, 6),
                 "nearest_e24_ohm": round(standard, 6),
                 "resistor_power_w": round(power, 6),
                 "power_at_e24_w": round(standard_power, 6)},
        assumptions=assumptions,
        safety=_safety_note(supply_voltage),
    )


def capacitors_series(capacitances: list[float]) -> dict:
    if len(capacitances) < 2:
        raise ValueError("Provide at least two capacitors.")
    if any(c <= 0 for c in capacitances):
        raise ValueError("Capacitances must be positive.")
    total = 1.0 / sum(1.0 / c for c in capacitances)
    return _result("capacitors_series", "1/C_total = 1/C1 + 1/C2 + ... + 1/Cn",
                   inputs={"capacitances_f": capacitances},
                   outputs={"total_capacitance_f": total},
                   assumptions=["Series capacitors share voltage; check individual "
                                "voltage ratings, ideally with balancing resistors."])


def capacitors_parallel(capacitances: list[float]) -> dict:
    if len(capacitances) < 2:
        raise ValueError("Provide at least two capacitors.")
    if any(c <= 0 for c in capacitances):
        raise ValueError("Capacitances must be positive.")
    total = sum(capacitances)
    return _result("capacitors_parallel", "C_total = C1 + C2 + ... + Cn",
                   inputs={"capacitances_f": capacitances},
                   outputs={"total_capacitance_f": total})


def rc_time_constant(resistance: float, capacitance: float) -> dict:
    if resistance <= 0 or capacitance <= 0:
        raise ValueError("Resistance and capacitance must be positive.")
    tau = resistance * capacitance
    return _result(
        "rc_time_constant", "tau = R x C ; Vc(t) = V x (1 - e^(-t/tau))",
        inputs={"resistance_ohm": resistance, "capacitance_f": capacitance},
        outputs={"tau_s": round(tau, 6),
                 "charge_63pct_s": round(tau, 6),
                 "charge_95pct_s": round(3 * tau, 6),
                 "charge_99pct_s": round(5 * tau, 6)},
        assumptions=["Charging from 0 V through a constant resistance; discharge "
                     "follows the same tau."],
    )


def battery_runtime(capacity_mah: float, load_ma: float) -> dict:
    if capacity_mah <= 0 or load_ma <= 0:
        raise ValueError("Capacity and load must be positive.")
    hours = capacity_mah / load_ma
    return _result(
        "battery_runtime", "hours = capacity (mAh) / load (mA)",
        inputs={"capacity_mah": capacity_mah, "load_ma": load_ma},
        outputs={"runtime_hours": round(hours, 3)},
        assumptions=["Ideal estimate: real runtime is typically 70-85% of this due to "
                     "discharge rate, temperature, age, and cutoff voltage."],
    )


TOOLS = {
    "ohms_law": ohms_law,
    "series_resistance": series_resistance,
    "parallel_resistance": parallel_resistance,
    "voltage_divider": voltage_divider,
    "led_resistor": led_resistor,
    "capacitors_series": capacitors_series,
    "capacitors_parallel": capacitors_parallel,
    "rc_time_constant": rc_time_constant,
    "battery_runtime": battery_runtime,
}
