"""Plot the two measured Basslink switch cases used in the report."""

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from extract_dispatch import OUT


def main():
    candidates = pd.read_csv(OUT / "case_replay.csv", parse_dates=["time"]).set_index("time")
    windows = (
        ("2026-02-01 04:05", "2026-02-01 04:25", "1 February 2026 · selected switch run turned off"),
        ("2026-02-04 17:35", "2026-02-04 17:55", "4 February 2026 · flow left the no-go zone"),
    )
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    figure, axes = plt.subplots(nrows=2, ncols=2, figsize=(10.2, 5.4), sharex="col", sharey="row",
                                gridspec_kw={"height_ratios": [1.0, 1.3]}, layout="constrained")
    for col, (first, last, title) in enumerate(windows):
        window = candidates.loc[first:last]
        axis = axes[0, col]
        axis.axhspan(-50, 50, color="#f3e9d1", label="No-go zone")
        axis.plot(window.index, window.flow, color="#2e3744", marker="o", label="Metered flow")
        axis.plot(window.index, window.previous_target, color="#78848d", linewidth=1.1, linestyle="--",
                  label="Prior dispatch target")
        axis.set_title(title, loc="left", fontsize=10, fontweight="bold")
        axes[1, col].plot(window.index, window.mms_on_rhs, color="#176977", marker="o",
                          drawstyle="steps-pre", label="Able RHS")
        axes[1, col].plot(window.index, window.mms_off_rhs, color="#b05b2c", marker="o",
                          drawstyle="steps-pre", label="Unable RHS")
        axes[1, col].set_ylim(-10_200, 1_300)
        axes[1, col].set_xlabel("NEM interval end (UTC+10)")
        axes[1, col].xaxis.set_major_locator(mdates.MinuteLocator(byminute=range(0, 60, 5), tz=window.index.tz))
        axes[1, col].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=window.index.tz))
        for panel in axes[:, col]:
            panel.grid(axis="y", color="#d5dade", linewidth=0.55)
            panel.set_axisbelow(True)
    axes[0, 0].set_ylabel("Basslink flow (MW)")
    axes[1, 0].set_ylabel("Published RHS (MW)")
    axes[0, 0].legend(loc="upper left", frameon=False)
    axes[1, 0].legend(loc="center left", frameon=False)
    figure.savefig(OUT / "observed_switches.png", dpi=180, facecolor="white")


if __name__ == "__main__":
    main()
