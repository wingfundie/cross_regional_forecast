"""Plot the delivery, pre-origin and delivery-capacitor diagnostic paths."""

import matplotlib

matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from collect import HERE


def main():
    evidence = pd.read_csv(HERE / 'transition_paths.csv', parse_dates=['end'])
    lead = evidence[evidence.lead_days.eq(21)]
    windows = {
        'ordinary_dusk': '20 February  ·  Ordinary MAX switch',
        'late_bypass_on': '27 February  ·  Capacitor bypass starts',
        'late_bypass_off': '27–28 February  ·  Capacitor bypass ends',
    }
    fig, axes = plt.subplots(3, 1, figsize=(10.2, 8.3), layout='constrained', facecolor='white')
    for axis, (window, title) in zip(axes, windows.items()):
        data = lead[lead.window.eq(window)]
        series = data.pivot(index='end', columns='method', values='forecast_rhs')
        published = data[data.method.eq('exact_delivery_replay')].set_index('end').actual_rhs.reindex(series.index)
        axis.step(series.index, published, color='#14253e', lw=2.8, where='post', label='Published dispatch RHS')
        axis.plot(series.index[-1], published.iloc[-1], 'o', color='#14253e', ms=4)
        axis.step(series.index, series.as_of_geometry_pv, color='#c55336', lw=2.1, where='post', label='Pre-origin state and PV')
        axis.step(series.index, series.oracle_caps, color='#087972', lw=1.9, ls='--', where='post', label='Delivery capacitor count supplied')
        axis.set(ylabel='RHS (MW)')
        axis.set_title(title, loc='left', pad=9, fontsize=11, fontweight='bold')
        axis.xaxis.set_major_locator(mdates.MinuteLocator(byminute=[0, 15, 30, 45]))
        axis.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
        axis.yaxis.set_major_formatter('{x:,.0f}')
        axis.grid(axis='y', alpha=.24)
        axis.spines[['right', 'top']].set_visible(False)
    fig.suptitle('SA MAXG at a 21-day lead', fontsize=17, fontweight='bold', x=.07, ha='left')
    axes[0].legend(loc='lower left', bbox_to_anchor=(0, 1.28), ncol=3, frameon=False, fontsize=9)
    axes[-1].set_xlabel('Five-minute interval ending in fixed NEM time · February 2026')
    fig.savefig(HERE / 'transition_paths.png', dpi=150)
    plt.close(fig)


if __name__ == '__main__':
    main()
