# RHS input availability register

The register records the exact dispatch RHS inputs for five equation versions and the evidence available for each input 8–56 days before delivery. It uses the public NEMDE case for 4 February 2026, interval ending at 04:05 NEM time. The input cutoff was 04:00. Original case and equipment metadata source hashes appear in the [February inventory provenance](../../rhs_replay/inventory/sources.json).

## Selected equations

| Equation | Program rows | External input occurrences | Distinct typed inputs | Located or jointly reconciled historically |
| --- | ---: | ---: | ---: | ---: |
| `V::S_NIL_MAXG_1` | 144 | 95 | 70 | 70 |
| `N::Q_NIL_KC` | 10 | 5 | 4 | 4 |
| `DATASNAP_TE_967_1` | 2 | 1 | 1 | 1 |
| `F_MAIN+NIL_MG_R60` | 166 | 127 | 122 | 119 |
| `F_MAIN++NIL_MG_R60` | 161 | 127 | 122 | 119 |

The five equations reference 173 distinct typed IDs in total. Program rows include the versioned constants, group terms, stack operations and shared equation calls. A physical input that appears twice has one typed ID and two input occurrences. The counts apply to the loaded dispatch formulation versions in the case. Public MMS definition tables distinguish dispatch, predispatch, ST PASA and generic equation scopes. Exact formulation at a future delivery interval requires that the applicable definition and invocation are known by the forecast issue time. [Equation coverage](equation_coverage.csv) · [AEMO generic constraint RHS data model](https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/MMS_156.htm)

- **South Australia.** The 70 IDs comprise 12 analog points, two entered values, one meter and 55 trader outputs. The named branch drivers include `NO_OF_BLKRG_CAP_IS`, `MW_BU_6F`, `SE_SUMLOAD_MW`, separate Pelican Point turbine measurements, Murraylink metered flow, site irradiance and available inverter count. `SA_ASEFS2` is an entered PV input. `SA_SAPN_CONTRL_PV` is a separate measured component. `SA_ASEFS2_DEF_HDRESS` and `PERIOD_ID_01` participate in the override path. A capacitor or PV state change can switch the program branch, so a coefficient on a single row is an incomplete RHS sensitivity. [Ordered term paths](equation_program.csv) · [Input register](equation_leaves.csv)
- **QNI and Terranora.** `A:TERRANORA_LOAD` appears in the squared flow-and-load term and as a direct coefficient of −0.6394. The `I:N-Q-MNSP1` meter is Terranora flow north, signed. It is distinct from the `NSW1-QLD1` target. The archived regional `R` reconstruction uses initial regional demand, demand change, aggregate dispatch error and allocated initial-flow losses. The NSW and QLD inputs reproduce their joint contribution in the sampled QNI formulation. The 72-interval validation showed why the public `TOTALDEMAND` series would change this result. The monitor separately matches `10000 + TERRANORA_LOAD` in this snapshot, with the first report generated 11 seconds after the case input cutoff. Use the monitor for earlier labels and anchors subject to actual receipt. [Regional components](qni_regional_components.csv) · [Prior QNI replay](../../rhs_replay/cases/case_guide.md) · [Monitor checks](monitor_inverse_checks.csv)
- **Basslink.** The matched mainland 60-second raise pair shares 122 typed IDs. The first five root terms are identical and the final shared expression differs between the two modes. For each equation the public snapshot leaves the exact `R:SA1` and `R:VIC1` constructions and the selected `W:BL_FREQ_ONSTATUS` run qualified. The `N:T-V-MNSP1` offer cap comes from the to-region offer. `I:T-V-MNSP1` is the northbound meter. `A:BL_PREVDI_TARGET` is the prior solver target. Neither series substitutes for the other. `S:BL_RVM_STATUS` and `S:BL_TAS50HZ_ONSTATUS` are separate observed status inputs. This register establishes dependencies and historical source routes for the pair. [Input register](equation_leaves.csv) · [AEMO implementation guidelines](https://aemo.com.au/-/media/files/stakeholder_consultation/consultations/nem-consultations/2023/constraints-implementation-guidelines/final-constraint-implementation-guidelines-v3.pdf) · [AEMO MNSP offer data model](https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/MMS_25.htm)

## Coverage in the full snapshot

The public case contains 1,125 active equations. There are 117 static equations. Of 1,008 dynamic equations, 744 have a historical candidate for every input under the inventory definition and 264 have at least one qualified dependency. These are input-location counts. Whole-equation replay and forecast validation require a separate test. A total of 27,044 program rows refer to 2,206 distinct external typed IDs across 24,282 equation–ID pairs. Nine IDs remain qualified: six unmatched trader values, two regional constructions and one selected switch run. [Equation coverage by ID](snapshot_equation_coverage.csv) · [Input coverage by type](snapshot_input_coverage.csv) · [Original equation-to-input relationships](../../rhs_replay/inventory/dependencies.csv)

| Public case type | Distinct typed inputs | Historical candidate located or jointly reconciled |
| --- | ---: | ---: |
| A | 731 | 731 |
| E | 397 | 397 |
| I | 6 | 6 |
| M | 1 | 1 |
| N | 1 | 1 |
| R | 4 | 2 |
| S | 641 | 641 |
| T | 424 | 418 |
| W | 1 | 0 |

The screenshot uses internal labels alongside the public SPD types. The case stores ASEFS2 rooftop inputs as `E` rows. Here `M` and `N` are the two directional MNSP offer types. `T` is trader initial MW and `G` is a group calculation. `X` calls a shared equation. `W` is the Basslink switch-run input. The snapshot includes no external `L` type. Apply a source mapping to each typed ID when transferring an internal label to the public case. [AEMO generic equation RHS data model](https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/MMS_158.htm) · [Snapshot input routes](snapshot_input_routes.csv)

The case's EMS metadata marks 362 of 397 `E` IDs as rating candidates. `DATA_MMS_ALERT1` is the exceptional `LDSH` candidate without a dated standing SPD match in the companion audit. The entered value 274 agrees with the same-version public `DATA_MMS_ALERT1` RHS of 10,274 in this interval. The independent routes are a confirmed future equipment/application mapping for Lismore line 9W1, or a separately modeled alert using lagged public monitor labels. An exact future applied value would require a received corresponding instruction or forecast. [Monitor checks](monitor_inverse_checks.csv) · [AEMO transmission equipment ratings](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/network-data/transmission-equipment-ratings)

## Issue-time evidence

No exact external value for future delivery at 8–56 days was verified for the selected equations in this audit. An eligible prior observation, dated standing setting, published outage booking, or daily availability cap can inform a future path. Preserve each input's source, issue and actual receipt times, delivery interval, sign or state definition, and branch assumptions. At the near edge of day 8, match actual delivery coverage before using ST PASA or ASEFS2. For later leads, choose an issued client forecast, an audited analogue, or a named scenario. MT PASA provides original-vintage daily availability inputs where the unit and run qualify. It does not supply five-minute trader output. Public next-day MNSP bid and offer releases can label earlier days, with a separate private accepted-offer path where access permits. [AEMO ST PASA load forecasting](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/nem-forecasting-and-planning/operational-forecasting/load-forecasting-in-pre-dispatch-and-stpasa) · [AEMO PASA publication](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/nem-forecasting-and-planning/forecasting-and-reliability/projected-assessment-of-system-adequacy) · [AEMO ASEFS2](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/nem-forecasting-and-planning/operational-forecasting/solar-and-wind-energy-forecasting/australian-solar-energy-forecasting-system) · [AEMO NOS](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/network-data/network-outage-schedule)

## Reproduce the register

From the repository root, regenerate the CSVs with `python reports/rhs_branch_addon/inputs/build_register.py`. Add `--check` to rebuild in memory and compare the exact output bytes. The script needs the existing February inventory tables, the cached DispatchIS archive and the local February `DUDETAILSUMMARY` archive. It checks dependency coverage against the original inventory and records source and output hashes. Treat retrospective registration matches as identity evidence. [Generator](build_register.py) · [Manifest](register_manifest.json)
