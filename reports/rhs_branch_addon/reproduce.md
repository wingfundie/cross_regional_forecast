# Reproducing the dispatch RHS addendum

Open the HTML report directly for offline reading. Its figures and evidence downloads are embedded. The accompanying archive contains the Markdown report, compact tables, source manifests and scripts. To recompute the analysis, use the original IC FLOW FORECASTING checkout with its existing public-data caches and Python environment. The bundle omits the underlying monthly market archives.

Run these commands from the repository root. The register check reads the earlier frozen case inventory. The load experiment reads three existing monthly constraint archives and retrieves one individual standing-rating file. The transformer experiment retrieves the public Transgrid workbook.

```powershell
python reports/rhs_branch_addon/inputs/build_register.py --check
python reports/rhs_branch_addon/field_audit.py
python reports/rhs_branch_addon/west_site.py
```

The [South Australian study](sa/README.md) gives the bounded archive collection command. The forecast experiment can use its saved extracts. The [Basslink study](pair/README.md) describes the required monthly archives, case members and original DispatchIS checks. Its extraction script creates the compact local inputs for the statistical evaluation.

```powershell
python reports/rhs_branch_addon/sa/experiment.py
python reports/rhs_branch_addon/pair/extract_dispatch.py
python reports/rhs_branch_addon/pair/replay_case.py
python reports/rhs_branch_addon/pair/compare_publication.py
python reports/rhs_branch_addon/pair/evaluate.py
python reports/rhs_branch_addon/rolling_bands.py
python reports/rhs_branch_addon/fresh_check.py
```

The last command reuses or retrieves three original daily files. Its numerical ranges and branch cutoffs are fixed before reading the September outcomes. The notebook-free report build uses Markdown, Matplotlib, Beautiful Soup and pandas. Offline browser checks require Playwright Chromium.

```powershell
python reports/rhs_branch_addon/build_report.py
python reports/rhs_branch_addon/verify.py
python .agents/skills/virtual-barrels-analysis/scripts/lint_virtual_barrels.py reports/rhs_branch_addon --strict-emdash
python -m pytest -q
```
