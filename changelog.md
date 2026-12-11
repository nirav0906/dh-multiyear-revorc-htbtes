# Changelog

## Unreleased

- `docs/output_contract.md`: every output file and column, with the brine-side formulas and
  the mode codes, for programs that read the results.
- HT-BTES library validity (charge temperature, network, discharge flow) and the recipe to
  regenerate a library for another brine or network in `docs/getting_started.md` section 10.
- `data/Munich_tech_data.xlsx`: the 10 MW cap on the gas boiler is removed (0 = unlimited,
  as in `Munich_tech_data_v3.xlsx`). It was not binding in the representative-day
  references, which are unchanged, but made the full-year N1 example infeasible in two
  peak hours of 2045.
- Brine-side columns in every dispatch table (`rep_dispatch_<year>.csv`,
  `dispatch_hourly_<year>.csv`, the `dispatch_<year>` sheets, and `dispatch_<year>.csv` of
  the full model, now written for every milestone): `Geo_mode`, `revORC_ORC_modules`,
  `revORC_HP_modules`, `revORC_mode`, `Brine_heat_MW`, `T_reinjection_C`. Formulas and mode
  codes in `src/dh_multiyear/brine.py`. Test references regenerated: only the new columns
  were added, objective, capacities and the existing columns are unchanged.
- Per-milestone brine resource: year-headed columns in the `Geothermal Resource` sheet
  override the `value` column for that milestone (e.g. a declining `T_prod` from a reservoir
  model). Direct-use ceiling, mode coupling, HTHP COP and revORC maps are evaluated per
  milestone in `run_rd.py` and `run_full.py`; plant ratings are the horizon maximum.
- Per-milestone network temperatures: optional `supply_temp_<year>` / `return_temp_<year>`
  columns in the hourly workbook, used by the geothermal modes, the revORC maps and the
  HT-BTES discharge rule. `network_temperatures(demand, year)` in `data_loader.py` selects
  them. The full model's efficiency parameter is now indexed by period as well.
- `NET_TEMP_SHIFT_K` shifts every supply/return temperature column.
- New test `tests/test_per_period_inputs.py` (declining production temperature, colder
  network in the last milestone). Existing references unchanged.

## 0.1.0 (2026-10-14)

First public version of the paper-2 code.

- Multi-year capacity-expansion and dispatch MILP (full 8,760 h, representative days,
  representative hours) for the Munich geothermal district-heating case.
- revORC: surrogate-based reversible ORC / heat-pump module on the geothermal brine.
- HT-BTES: g-function field simulation, age-block storage surrogate, direct-use discharge rule,
  field-size enumeration.
- Technology workbooks of the paper (DEA-based data), HT-BTES libraries for the measured and the
  10 K colder network, public DE-LU spot prices, and a synthetic hourly example workbook with
  its generator.
