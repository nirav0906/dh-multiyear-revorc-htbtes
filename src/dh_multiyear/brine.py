"""Brine-side bookkeeping of the geothermal plant.

The optimisation works in heat; the brine temperature returned to the reservoir
follows from it. These helpers turn a dispatch (heat to the network, reinjected
must-run surplus, ORC brine draw, heat-pump outputs) into the heat drawn from the
brine and the reinjection temperature, and label the operating modes. They are
used by the reporting of ``run_rd.py`` and ``run_full.py`` and can be called on
any dispatch table (see ``docs/output_contract.md``).

Heat balance of the brine loop (per hour, MW):

    Q_brine = (gen_geo - reinject)              direct use, brine cooled in the DH exchanger
            + orc_modules * q_in_orc            ORC evaporator, parallel at wellhead temperature
            + sum_HP gen_HP * (1 - 1 / COP_HP)  series heat pumps on the low-grade slice
                                                (SAPHEA HTHP and revORC in HP mode)

    T_reinjection = T_prod - 1000 * Q_brine / (m_dot * cp)

The reinjected must-run surplus (``reinject``) is brine that passes the plant
without being cooled, so it is not part of ``Q_brine``. Because every mode
ceiling in the model is derived from the same brine flow and ``T_inject_min``,
``T_reinjection`` never falls below ``T_inject_min`` (up to solver tolerance).

Mode codes (integers, so the CSV stays numeric):

    GEO_MODE      0 = DU direct use, 1 = CI capacity increase, 2 = TI temperature increase
    REVORC_MODE   0 = off, 1 = ORC, 2 = HP, 3 = both (modules split within the hour)
"""

from __future__ import annotations

from typing import Iterable, Tuple

GEO_MODE = {"DU": 0, "CI": 1, "TI": 2}
REVORC_MODE = {"off": 0, "ORC": 1, "HP": 2, "both": 3}
GEO_MODE_LABEL = {v: k for k, v in GEO_MODE.items()}
REVORC_MODE_LABEL = {v: k for k, v in REVORC_MODE.items()}


def heat_pump_brine_draw_MW(heat_output_MW: float, cop: float) -> float:
    """Heat a heat pump takes from the brine for ``heat_output_MW`` at ``cop``
    (COP on the heat-out / electricity-in basis): output minus electricity."""
    if heat_output_MW <= 0.0 or cop <= 1.0:
        return 0.0
    return heat_output_MW * (1.0 - 1.0 / cop)


def brine_heat_MW(
    geo_to_network_MW: float,
    orc_brine_MW: float = 0.0,
    heat_pumps: Iterable[Tuple[float, float]] = (),
) -> float:
    """Heat drawn from the brine in one hour, MW.

    ``geo_to_network_MW`` is the direct-use heat delivered to the network, i.e.
    geothermal generation minus the reinjected surplus. ``orc_brine_MW`` is the
    brine heat taken by the ORC evaporators (modules times per-module draw).
    ``heat_pumps`` holds ``(heat_output_MW, cop)`` pairs of the series heat pumps.
    """
    q = max(float(geo_to_network_MW), 0.0) + max(float(orc_brine_MW), 0.0)
    for heat_out, cop in heat_pumps:
        q += heat_pump_brine_draw_MW(float(heat_out), float(cop))
    return q


def reinjection_temperature_C(
    T_prod_C: float,
    brine_mass_flow_kg_s: float,
    brine_cp_kJ_kgK: float,
    brine_heat_MW_: float,
) -> float:
    """Brine temperature returned to the reservoir for a given heat draw."""
    return float(T_prod_C) - 1000.0 * float(brine_heat_MW_) / (
        float(brine_mass_flow_kg_s) * float(brine_cp_kJ_kgK))


def geo_mode_code(y_ci: float, y_ti: float) -> int:
    """Mode of the geothermal plant from the two SAPHEA binaries."""
    if y_ti is not None and float(y_ti) > 0.5:
        return GEO_MODE["TI"]
    if y_ci is not None and float(y_ci) > 0.5:
        return GEO_MODE["CI"]
    return GEO_MODE["DU"]


def revorc_mode_code(orc_modules: float, hp_modules: float, tol: float = 1e-3) -> int:
    """Mode of the revORC fleet from the module counts running in each mode."""
    orc = float(orc_modules) > tol
    hp = float(hp_modules) > tol
    if orc and hp:
        return REVORC_MODE["both"]
    if orc:
        return REVORC_MODE["ORC"]
    if hp:
        return REVORC_MODE["HP"]
    return REVORC_MODE["off"]
