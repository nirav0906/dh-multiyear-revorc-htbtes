# Output contract

What a run writes, where, and what each column means. Written for programs that read
the results (for example a coupling that hands the brine reinjection temperature to a
reservoir model), so names and units are listed exactly as they appear in the files.
Everything here is produced by `run_rd.py` (representative days, folder `results/rd/`) and
`run_full.py` (full 8,760 h, folder `results/full/` or `RESULTS_SUBDIR`); `run_rh.py` is
experimental and not covered.

Run folder: `results/<rd|full>/MILP_<YYYYMMDD_HHMMSS>_<SCENARIO><tags>/`. `<tags>` encode
the settings that differ from the defaults (clustering days, BTES design, price multipliers,
`RUN_TAG`). `RESULTS_ROOT` moves the `results/` folder (rd); `RESULTS_SUBDIR` renames the
`full` folder.

Conventions: heat and power in MW (thermal unless the name says electricity), energy in MWh,
temperatures in °C, money in EUR of the model's base year, milestone years as integers
(`2025`, `2030`, …). Hours are 0-based within the year (`Hour` 0 … 8759) or within a
representative day (`hour` 0 … 23). All CSV files are comma-separated with a header row and
hold only numbers, so they load with `pandas.read_csv` without options.

## 1. Hourly dispatch tables

Three files share one column set. The RD run writes the exact solution on the
representative days and a reconstruction of the 8,760 h; the full run writes the 8,760 h
directly.

| File | Produced by | Rows |
|---|---|---|
| `rep_dispatch_<year>.csv` | rd | one per (representative day, hour); the heat balance is exact here |
| `dispatch_hourly_<year>.csv` | rd, full | 8,760 per milestone; for rd each real day carries the dispatch of its representative day |
| `dispatch_<year>.csv` | full | 8,760 per milestone, the full model's own hourly solution |

Columns, in the order written. A column is present only when the model has the component.

| Column | Unit | Meaning |
|---|---|---|
| `rep_day`, `hour` | – | (rep only) representative-day index and hour of day |
| `weight_days` | d | (rep only) number of real days the representative day stands for |
| `rep_demand_MW` / `Demand_MW` | MW | heat demand of the milestone in that hour |
| `Hour` | – | (hourly files) hour of the year, 0 … 8759 |
| `<technology name>` | MW | heat delivered by that technology, one column per technology with capacity (`Geothermal Heat`, `Gas Boiler`, `HTHP`, `RevORC HP`, …). `Geothermal Heat` is the gross geothermal heat, including the reinjected surplus below |
| `Reinjection_MW` | MW | geothermal must-run surplus that is not delivered but returned to the reservoir hot (not in `dispatch_hourly_<year>.csv` of the rd run; see the `dispatch_<year>` sheet of `results_rd.xlsx`) |
| `<storage> (discharge)`, `<storage> (charge)` | MW | storage flows, charge written negative; only storages that are used |
| `BTES (discharge)`, `BTES (charge)` | MW | HT-BTES flows, charge negative |
| `geo_on` | 0/1 | (full) geothermal unit on |
| `ORC_electricity_MW` | MW_el | revORC net electricity in ORC mode |
| `Geo_mode` | code | 0 = direct use (DU), 1 = capacity increase (CI), 2 = temperature increase (TI) |
| `revORC_ORC_modules`, `revORC_HP_modules` | modules | revORC modules running in ORC and in HP mode (continuous) |
| `revORC_mode` | code | 0 = off, 1 = ORC, 2 = HP, 3 = both (modules split within the hour) |
| `Brine_heat_MW` | MW | heat drawn from the brine, see below |
| `T_reinjection_C` | °C | brine temperature returned to the reservoir, see below |

Brine heat and reinjection temperature (`src/dh_multiyear/brine.py`):

```
Brine_heat_MW   = (Geothermal Heat − Reinjection_MW)             direct use, brine cooled in the network exchanger
                + revORC_ORC_modules · q_in_ORC                   ORC evaporators, parallel at wellhead temperature
                + Σ_HP  heat_HP · (1 − 1 / COP_HP)                series heat pumps (HTHP, revORC in HP mode)
T_reinjection_C = T_prod − 1000 · Brine_heat_MW / (brine_mass_flow · brine_cp)
```

`T_prod`, `brine_mass_flow` and `brine_cp` are the values of the `Geothermal Resource` sheet
for that milestone (year columns, if present). `q_in_ORC` is the per-module brine draw of the
revORC surrogate in that hour, `COP_HP` the hourly COP the model used. The reinjected surplus
is brine that passes the plant without being cooled and is therefore not part of
`Brine_heat_MW`. Because every mode ceiling is derived from the same brine flow and
`T_inject_min`, `T_reinjection_C` is never below `T_inject_min` and never above `T_prod`
(solver tolerance aside). With `Brine_heat_MW = 0` the brine returns at `T_prod`.

Mapping representative days to the year (rd): `tsa_summary.csv` reports the clustering
error; the representative day of each real day is not written as a file. If you need it,
read `rep_dispatch_<year>.csv` and `dispatch_hourly_<year>.csv` together: every real day in
the hourly file equals one representative day row block.

## 2. Workbook `results_rd.xlsx` (rd and full)

| Sheet | Content |
|---|---|
| `summary` | `model`, `objective_EUR` (total discounted system cost, the minimised objective), `variables`, `constraints`, `milp` |
| `computational` | solver, threads, MIP gap, wall time (`Parameter`, `Value`) |
| `capacity`, `generation`, `co2_by_tech` | milestone × technology: installed MW, annual MWh, annual tCO2 |
| `cost_co2_breakdown` | one row per technology and milestone: `Capacity_added_MW`, `Capacity_total_MW`, `Annual_generation_MWh`, `Fuel_consumption_MWh`, `CO2_emissions_tCO2`, `CAPEX_EUR`, `OPEX_fix_EUR`, `OPEX_var_EUR`, `Fuel_cost_EUR`, `Carbon_cost_EUR`, `Total_running_cost_EUR` (annual values of the milestone year, undiscounted) |
| `running_cost_by_tech`, `capex_by_tech`, `fuel_cost_by_tech` | pivots of the breakdown |
| `dispatch_<year>` | the 8,760-h table of section 1 including `Reinjection_MW` and the brine columns |
| `soc_<year>` | storage state of charge per hour (with storages) |
| `mode_stats`, `mode_hours`, `mode_heat_gen` | geothermal mode statistics per milestone: hours, heat, average COP, demand and supply temperature per mode |
| `mode_dispatch_<year>` | `Hour`, `Demand_MW`, `Mode` (text DU/CI/TI), `Mode_DU`, `Mode_CI`, `Mode_TI` (0/1) |
| `hthp_economics` | HTHP versus boiler variable cost per milestone (diagnostic) |

## 3. Other files

| File | Columns |
|---|---|
| `lcoh_by_period.csv` | `period`, `annual_demand_MWh`, `capex_annual_EUR`, `opex_fix_EUR`, `var_fuel_co2_EUR`, `chp_revenue_EUR`, `total_annual_cost_EUR`, `lcoh_EUR_per_MWh` |
| `computational_params.csv` | `Parameter`, `Value` (model size, solver settings, wall time, MIP gap) |
| `tsa_summary.csv` | (rd) `Metric`, `Value`: clustering error of the representative days |
| `revorc_summary.csv` | (with revORC) per `period`: `modules`, `cap_MWth`, `hthp_cap_MWth`, `orc_elec_MWh_a`, `orc_brine_heat_MWh_a`, `orc_revenue_EUR_a`, `brine_pump_el_MWh_a`, `hp_heat_MWh_a` |
| `revorc_hourly_<year>.csv` | `hour`, `sell_price_EUR_MWh`, `orc_el_MW`, `hp_heat_MW`, `reinject_MW` |
| `revorc_price_stats.csv` | per `period`: `orc_hours`, `orc_MWh`, `realized_price_EUR_MWh`, `mean_sell_price_EUR_MWh`, `value_factor`, `min_price_running`, `max_price_idle`, `neg_price_run_hours` |
| `summary.csv` | (full) `objective_NPV_EUR` (the total discounted system cost; the column name is historical), `wall_time_s`, `geo_shutdown_allowed`, `scenario`, `mipgap`, `excl_pick` |
| `geo_operation_summary.csv` | (full) per `year`: `geo_gen_GWh`, `gas_gen_GWh`, `hthp_gen_GWh`, `reinjection_GWh`, `geo_on_hours`, `geo_off_hours`, `geo_shutdown_events`, `high_reinjection_hours`; with revORC also `revorc_modules`, `orc_elec_GWh`, `orc_brine_GWh`, `orc_revenue_kEUR`, `orc_hours`, `hp_heat_GWh` |
| `btes_timeseries.xlsx`, `btes_*.png` | (with a field) storage state, charge and discharge over the horizon |
| `run.log`, `gurobi.log`, `incumbent_<k>.sol` | run log with every override and derived capacity, solver log, incumbents |
| `*.png` | figures (capacity evolution, generation mix, dispatch, modes, clustering) |

## 4. Stability

The columns of section 1 are checked by the regression tests (`tests/`), which compare the
complete `rep_dispatch_<year>.csv` of the N1 example cases with stored references. A change
of names, order or values fails the tests, so a change of this contract comes with a
regenerated reference and a changelog entry. New columns are appended at the end.
