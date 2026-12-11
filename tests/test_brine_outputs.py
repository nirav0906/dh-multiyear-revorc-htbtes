"""Brine-side columns of the dispatch tables (dh_multiyear/brine.py).

Unit checks of the formulas, and a consistency check of the columns stored in the
N1 references: geothermal heat net of reinjection is the only brine draw in N1
(no heat pump, no revORC), so T_reinjection_C must equal
T_prod - 1000 * (Geothermal Heat - Reinjection_MW) / (m_dot * cp) in every slot,
stay between T_inject_min and T_prod, and the mode code must be a valid value.
"""

import math

import pandas as pd
import pytest

from dh_multiyear import brine
from reference_cases import CASES, COMMON_ENV, REPO, load_reference


def test_brine_heat_and_reinjection_temperature():
    # direct use only: 17.38 MW cools 81.52 kg/s of brine by 51 K (106 -> 55 C)
    q = brine.brine_heat_MW(17.38)
    assert math.isclose(brine.reinjection_temperature_C(106.0, 81.52, 4.18, q), 55.0, abs_tol=0.01)
    # a heat pump draws output minus electricity; COP <= 1 or no output draws nothing
    assert math.isclose(brine.heat_pump_brine_draw_MW(5.0, 5.0), 4.0)
    assert brine.heat_pump_brine_draw_MW(0.0, 5.0) == 0.0
    assert brine.heat_pump_brine_draw_MW(5.0, 1.0) == 0.0
    # all three draws add up
    q = brine.brine_heat_MW(10.0, 2.0, [(5.0, 5.0), (2.5, 2.5)])
    assert math.isclose(q, 10.0 + 2.0 + 4.0 + 1.5)
    # no draw: brine returns at production temperature
    assert brine.reinjection_temperature_C(106.0, 81.52, 4.18, 0.0) == 106.0


def test_mode_codes():
    assert brine.geo_mode_code(0, 0) == brine.GEO_MODE["DU"] == 0
    assert brine.geo_mode_code(1, 0) == brine.GEO_MODE["CI"] == 1
    assert brine.geo_mode_code(0, 1) == brine.GEO_MODE["TI"] == 2
    assert brine.geo_mode_code(0.9999, 0.0001) == 1
    assert brine.revorc_mode_code(0, 0) == 0
    assert brine.revorc_mode_code(2.0, 0) == 1
    assert brine.revorc_mode_code(0, 1.5) == 2
    assert brine.revorc_mode_code(1.0, 1.0) == 3
    assert brine.revorc_mode_code(1e-6, 1e-6) == 0
    assert brine.GEO_MODE_LABEL[2] == "TI" and brine.REVORC_MODE_LABEL[3] == "both"


@pytest.mark.parametrize("name", sorted(CASES))
def test_reference_columns_consistent(name):
    geo = pd.read_excel(REPO / "data" / COMMON_ENV["TECH_DATA"], sheet_name="Geothermal Resource")
    res = dict(zip(geo["parameter"], geo["value"]))
    ref = load_reference(name)
    for year, d in ref["rep_dispatch"].items():
        cols = d["columns"]
        for key in ("Geo_mode", "Brine_heat_MW", "T_reinjection_C", "Reinjection_MW"):
            assert key in cols, f"{name} {year}: {key} missing"
        df = pd.DataFrame(d["rows"], columns=cols)
        assert set(df["Geo_mode"].unique()) <= set(brine.GEO_MODE.values())
        net = df["Geothermal Heat"] - df["Reinjection_MW"]
        assert (df["Brine_heat_MW"] - net).abs().max() < 1e-5            # N1: direct use only
        t_expected = res["T_prod"] - 1000.0 * net / (res["brine_mass_flow"] * res["brine_cp"])
        assert (df["T_reinjection_C"] - t_expected).abs().max() < 1e-5
        assert df["T_reinjection_C"].min() >= res["T_inject_min"] - 1e-6
        assert df["T_reinjection_C"].max() <= res["T_prod"] + 1e-6
