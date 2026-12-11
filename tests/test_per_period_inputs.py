"""Per-milestone brine resource and network temperatures (scenario N1, example data).

The 'Geothermal Resource' sheet may carry one column per milestone year that
overrides the `value` column for that year, and the hourly workbook may carry
`supply_temp_<year>` / `return_temp_<year>` columns. Both are written on the fly
into copies of the example workbooks and solved with HiGHS, MIP gap 0.

Case A: the production temperature falls from 106 C (2025) to 101 C (2045); it
stays above the 100 C supply maximum of the example network, so no slot needs the
temperature-increase mode (which the HTHP-free N1 could not serve). The network is
unchanged; the gas boiler cap of the default workbook is lifted so the peak stays
feasible. The direct-use ceiling of 2045 is then
m_dot * cp * (101 - 55) / 1000 = 15.67 MW, below the 16.87 MW the example demand
lets the plant deliver in the reference run, so the 2045 dispatch must stay
below it while 2025 is unchanged.

Case B: as A, but the 2045 network runs 10 K colder (`supply_temp_2045`,
`return_temp_2045`) and the design return of 2045 is 45 C. The colder return lets
the brine be cooled further, so the 2045 geothermal peak must again exceed 15.67 MW.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from reference_cases import COMMON_ENV, REPO, _MODEL_ENV_PREFIXES, load_reference

T_PROD_2045 = 101.0
Q_DU_2045_A = 81.52 * 4.18 * (T_PROD_2045 - 55.0) / 1000.0     # 15.67 MW


def _write_workbooks(out: Path, colder_return_2045: bool) -> tuple[Path, Path]:
    src_tech = REPO / "data" / COMMON_ENV["TECH_DATA"]
    src_dh = REPO / "data" / COMMON_ENV["DH_DATA"]
    tech = out / "tech_pp.xlsx"
    dh = out / "dh_pp.xlsx"

    # technology workbook: copy every sheet, add year columns to 'Geothermal Resource'
    sheets = pd.read_excel(src_tech, sheet_name=None)
    # the default workbook caps the gas boiler at 10 MW (not binding in the reference
    # run); with the smaller 2045 geothermal ceiling the peak would be infeasible
    hg = sheets["Heat Generators"]
    hg.loc[hg["name"] == "Gas Boiler", "Maximal Output Power [MW]"] = 0
    geo = sheets["Geothermal Resource"]
    t_prod = {2025: 106.0, 2030: 104.75, 2035: 103.5, 2040: 102.25, 2045: T_PROD_2045}
    for year, tp in t_prod.items():
        col = [None] * len(geo)
        col[geo.index[geo["parameter"] == "T_prod"][0]] = tp
        if colder_return_2045 and year == 2045:
            col[geo.index[geo["parameter"] == "T_return_design"][0]] = 45.0
        geo[str(year)] = col
    with pd.ExcelWriter(tech) as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)

    # hourly workbook: optional colder 2045 return
    if colder_return_2045:
        d = pd.read_excel(src_dh)
        d["return_temp_2045"] = d["return_temp"] - 10.0
        d["supply_temp_2045"] = d["supply_temp"] - 10.0
        d.to_excel(dh, sheet_name="List1", index=False)
    else:
        shutil.copy(src_dh, dh)
    return tech, dh


def _run(out: Path, tech: Path, dh: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(_MODEL_ENV_PREFIXES)}
    env.update(COMMON_ENV)
    env.update({"SCENARIO": "N1", "N_TYPICAL_DAYS": "4",
                "TECH_DATA": str(tech), "DH_DATA": str(dh), "RESULTS_ROOT": str(out)})
    proc = subprocess.run([sys.executable, str(REPO / "run_rd.py")], cwd=REPO, env=env,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-3000:]
    run_dir = next((out / "results" / "rd").iterdir())
    geo = {}
    for csv in sorted(run_dir.glob("rep_dispatch_*.csv")):
        df = pd.read_csv(csv)
        year = csv.stem.removeprefix("rep_dispatch_")
        geo[year] = df["Geothermal Heat"]
        # heat delivered to the network (the must-run surplus is reinjected)
        geo[year + "_net"] = df["Geothermal Heat"] - df["Reinjection_MW"]
    return geo


@pytest.fixture(scope="module")
def case_a(tmp_path_factory):
    out = tmp_path_factory.mktemp("pp_a")
    return _run(out, *_write_workbooks(out, colder_return_2045=False))


@pytest.fixture(scope="module")
def case_b(tmp_path_factory):
    out = tmp_path_factory.mktemp("pp_b")
    return _run(out, *_write_workbooks(out, colder_return_2045=True))


def test_first_period_unchanged(case_a):
    ref = load_reference("n1_4days")["rep_dispatch"]["2025"]
    i = ref["columns"].index("Geothermal Heat")
    ref_geo = [row[i] for row in ref["rows"]]
    assert case_a["2025"].tolist() == pytest.approx(ref_geo, abs=1e-4)


def test_declining_t_prod_caps_last_period(case_a):
    ref = load_reference("n1_4days")["rep_dispatch"]["2045"]
    i = ref["columns"].index("Geothermal Heat")
    assert max(row[i] for row in ref["rows"]) > Q_DU_2045_A + 0.5   # the cap is active
    assert case_a["2045"].max() <= Q_DU_2045_A + 1e-3
    assert case_a["2040"].max() <= 81.52 * 4.18 * (102.25 - 55.0) / 1000.0 + 1e-3


def test_colder_return_in_last_period_raises_ceiling(case_a, case_b):
    assert case_b["2045_net"].max() > case_a["2045_net"].max() + 1.0
    # The other milestones share network and resource in both cases, so the heat
    # delivered to the network is the same. The plant rating is the largest design
    # capacity over the horizon (19.08 MW in B, 17.38 MW in A), and the must-run
    # minimum load with it, so the reinjected surplus may differ.
    for year in ("2025", "2030", "2035", "2040"):
        assert case_b[year + "_net"].tolist() == pytest.approx(
            case_a[year + "_net"].tolist(), abs=1e-4)
