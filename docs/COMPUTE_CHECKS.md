# Compute-efficient verification

## Resume before starting work

Check the branch, working tree, active workers and the last recorded command.
On Windows, this shows local Python workers and their parent process IDs.
Keep command lines private because they may contain credentials.

```powershell
git status -sb
Get-CimInstance Win32_Process |
    Where-Object { $_.Name -like 'python*.exe' } |
    Select-Object ProcessId, ParentProcessId, CommandLine
```

If a worker already owns the same check, follow its output. If it exited,
compare the log, exit status and tested revision with the current tree.
For a campaign, use its ledger and checkpoint validation to resume the
first incomplete stage. Do not transfer ownership while a healthy worker
is running. For a report edit, use its cached rebuild command.

## Short feedback during development

Run the affected test module or node first. For example, a saved repository
run in [the bid-stack QA record](../reports/bidstack_v25_lean/qa/repository_pytest.xml)
took 1,393.568 seconds for 861 tests. Its only failure was the offline
workbook hash check. Reproduce that failure directly before making changes.

```powershell
python -m pytest -q tests/bidstack/test_end_to_end_integration.py::test_offline_workbook
```

For several failures in this checkout, use pytest's local failure cache.

```powershell
python -m pytest -q --last-failed --last-failed-no-failures=none
```

An empty or stale failure cache cannot establish that a run passed.
Keep the original evidence intact and investigate any hash mismatch.
Rebuilding a model or updating a reference hash can conceal the failure.

## Keep shared capacity available

Run CPU benchmarks without a competing campaign. To limit native worker
pools for routine checks on a shared machine, set the following in a fresh
PowerShell session. These example values are per process. They do not cap
the total number of child processes, memory or disk space. Close the shell
afterward to discard its settings. Use the campaign's declared settings
for reproducibility and dedicated timing runs.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '2'
$env:NUMBA_NUM_THREADS = '4'
$env:POLARS_MAX_THREADS = '2'
```

## Full-suite handoff

Run the full suite from the repository root after the focused checks.
Root-level pytest discovery skips only the generated data, model and
result trees added to `collect_ignore`. Mounted fixtures remain available.
Restricting the final command to `tests/` would omit checks under
`rebid_mistress/` and `reports/`.

```powershell
$run = Join-Path $env:TEMP ("nemic-tests-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $run | Out-Null
Write-Output $run
git rev-parse HEAD | Set-Content "$run/revision.txt"
git status --short | Set-Content "$run/status.txt"
python -m pytest -q --durations=20 --junitxml="$run/results.xml" *> "$run/pytest.log"
$LASTEXITCODE | Set-Content "$run/exit.txt"
```

Record the run directory and any uncommitted changes in the handoff. A
missing exit file means the outcome is unknown. On another machine or
after a change to code, dependencies, inputs or protocol, revalidate the
affected checks. Keep logs and XML local.
