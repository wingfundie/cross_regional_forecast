"""Shared presentation of the corridor evidence. No interval-cache reads or acquisition."""
from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from nemic.attribution.report import pct

NETWORK = 'September 2024 to June 2026'
CONTEXT = 'October 2021 to June 2026'
SPLITS = {'discovery':'September 2024 to June 2025', 'replication':'September 2025 to June 2026', 'descriptive':'July and August 2025'}
REGIONS = ('NSW','QLD','VIC','SA','TAS')
COLOURS = ('#126970','#ac5428','#38699a','#845f91','#526274')


def direction(code):
    for region in REGIONS:
        if code.startswith(region) and code[len(region):] in REGIONS:
            return region + ' to ' + code[len(region):]
    raise ValueError(f'Unknown settlement direction: {code}')


def data(ev, key, asset=None, side=None):
    frame = ev['corridor_' + key]
    if asset is not None:
        frame = frame.loc[frame.asset.eq(asset)]
    if side is not None:
        frame = frame.loc[frame.direction.eq(side)]
    return frame


def fmt(value, digits=0):
    if pd.isna(value):
        return 'not observed'
    if isinstance(value, (float, int, np.number)):
        return f'{value:,.{digits}f}'
    return str(value)


def fig_axes(n=1, height=None):
    fig = Figure(figsize=(9.2, height or 2.7*n+0.8), dpi=125, layout='constrained', facecolor='white')
    axes = fig.subplots(n, 1, squeeze=False)[:, 0]
    for ax in axes:
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='y', alpha=.17)
    return fig, axes

# Keep the main argument visible while retaining the complete supporting rows in both editions.
SUPPORTING_TABLES = frozenset({'pathways', 'secondary', 'physical_states', 'flow_causes', 'spell_timing',
                               'persistence_pressure', 'cases', 'case_plants', 'case_unit_terms', 'falsification'})


def table(r, key, title, note, frame, columns, digits=1):
    """columns is an ordered (field, reader-facing label) sequence."""
    if frame.empty:
        r.p(f'{title}: no qualifying observations were recorded. {note}', 'corridor_'+key)
        return
    names, labels = zip(*columns)
    rows = [[direction(v) if col == 'direction' else fmt(v, 0 if isinstance(v, (int, np.integer)) else digits)
             for col, v in zip(names, row)] for row in frame.loc[:,list(names)].itertuples(index=False, name=None)]
    r.table(title, note, labels, rows, 'corridor_'+key, supporting=key in SUPPORTING_TABLES)


def surface(r, frame, asset, side):
    for pressure, bins in frame.groupby('pressure', sort=False):
        cells = bins.groupby(['pressure_bin','headroom_bin'])[['hours','eligible_starts','onsets']].sum(min_count=1)
        order = ['low','middle','high','unobserved']
        counts = cells.hours.unstack().reindex(index=order, columns=order).dropna(how='all').dropna(how='all',axis=1)
        rates = cells.onsets.div(cells.eligible_starts.where(cells.eligible_starts.gt(0))).unstack().reindex_like(counts)
        fig, (ax,) = fig_axes(height=max(3.2, 1.9+.5*len(counts)))
        im = ax.imshow(rates.to_numpy(dtype=float)*100, cmap='BuGn', vmin=0, vmax=max(1, rates.max().max()*100), aspect='auto')
        ax.grid(False)
        for i, j in np.ndindex(rates.shape):
            v = rates.iat[i,j]; n = counts.iat[i,j]
            label = (pct(v) if pd.notna(v) else 'n/a') + '\n' + (fmt(n)+' h' if pd.notna(n) else 'no bin')
            ax.text(j,i,label,ha='center',va='center',fontsize=9,color='white' if pd.notna(v) and 100*v > im.get_clim()[1]*.65 else '#183342')
        ax.set(xticks=range(len(counts.columns)), xticklabels=counts.columns, yticks=range(len(counts)), yticklabels=counts.index,
               xlabel='Pre-event directional headroom bin (MW)', ylabel='Transfer-pressure bin',
               title=direction(side)+' | '+{'gas_basis':'Brisbane less Sydney gas price (A$/GJ)', 's_solar_available':'Origin available solar (MW)',
                   's_inland_solar_available':'Inland origin solar availability (MW)', 's_wind_available':'Origin available wind (MW)',
                   'd_residual_ramp':'Destination residual-demand ramp (MW)'}.get(pressure, str(pressure).replace('_',' ')))
        fig.colorbar(im,ax=ax,label='Onsets per eligible start (%)')
        r.figure(fig, f'{asset}: pressure at different levels of headroom', f'{NETWORK}. Cells give incidence and contributing hours; {fmt(bins.onsets.sum())} onsets across {fmt(bins.eligible_starts.sum())} eligible starts. Unknown incidence is not zero.', 'corridor_surface')
    if frame.empty:
        r.p(f'No measured pressure and headroom bins qualified for {direction(side)} in {NETWORK}.', 'corridor_surface')


def trace(r, frame, asset, side, case):
    event = frame[frame['sample'].eq('event')]; analogue = frame[frame['sample'].eq('analogue')]
    if event.empty:
        r.p(f'{case}: no event trace was retained for {direction(side)}.', 'corridor_cases', 'corridor_case_trace')
        return
    mid = event.loc[event.minutes.eq(0)]
    descriptors = [('flow','Scheduled'), ('limit','Reported limit'), ('other_route_flow','Other route')]
    if asset == 'Basslink':
        generation = [('s_output_hydro','Origin hydro'),('d_output_hydro','Destination hydro'),('s_wind','Origin wind'),('d_wind','Destination wind')]
    elif asset in ('Heywood','Murraylink') or side in ('NSWQLD','NSWVIC'):
        generation = [('s_wind','Origin wind'),('d_wind','Destination wind'),('s_solar','Origin solar'),('d_solar','Destination solar')]
    else:
        generation = [('s_output_gas','Origin gas'),('d_output_gas','Destination gas'),('s_output_coal','Origin coal'),('d_output_coal','Destination coal')]
    panels = [(descriptors,'MW'), ([('origin_price','Origin'),('destination_price','Destination')],'A$/MWh'),
              (generation,'Generation (MW)'),
              ([('positive_cash','Positive pool'),('negative_cash','Negative pool'),('signed_asset_cash','Signed asset')],'A$ per interval')]
    panels.insert(1,([('binding','Verified economic binding')],'State (0 / 1)'))
    fig, axes = fig_axes(len(panels), height=10.5)
    for ax, (series, unit) in zip(axes, panels):
        for sample, style in ((event,'-'), (analogue,'--')):
            if sample.empty:
                continue
            # Reindex the native clock. Do not draw a segment across a missing interval.
            x = sample.set_index('minutes', verify_integrity=True).reindex(range(-120,121,5))
            for j,(col,label) in enumerate(series):
                if not x[col].notna().any():
                    continue
                ax.plot(x.index, x[col], color=COLOURS[j], ls=style, lw=1.35, drawstyle='steps-post' if 'output' in col or col=='binding' else 'default', label=label if style=='-' else '_nolegend_')
        ax.axvline(0,color='#293643',ls=':',lw=1); ax.set_ylabel(unit); ax.set_xlim(-120,120)
        if unit=='State (0 / 1)':
            ax.set(yticks=[0,1],ylim=(-.12,1.12))
        else:
            ax.yaxis.set_major_locator(MaxNLocator(4))
        handles,labels=ax.get_legend_handles_labels()
        if handles:
            ax.legend(handles,labels,fontsize=8,ncol=4,loc='lower left',bbox_to_anchor=(0,1),frameon=False)
    axes[-1].set_xlabel('Minutes from each selected interval end (fixed NEM time)')
    desc = (f'At minute zero: {fmt(mid.equation_meaning.iloc[0])}. Linked equation: {fmt(mid.equations.iloc[0])}; reported setter {fmt(mid.setter.iloc[0])}, published setter marginal value {fmt(mid.setter_marginalvalue.iloc[0],2)}. ' if len(mid) else '')
    desc += f'{len(event)} event and {len(analogue)} analogue observations out of 49 possible on each clock. '
    desc += 'State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. '
    desc += 'Dashed lines use the separate comparison date.' if len(analogue) else 'No eligible nonbinding trace is available.'
    r.figure(fig, f'{asset}, {direction(side)}: {case} at {fmt(mid.time.iloc[0]) if len(mid) else "selected interval"}', desc+' Cash is notional for pre-regulation Basslink.', 'corridor_case_trace', 'corridor_cases')


def cash_curve(r, ev, asset, sides, cases):
    x=data(ev,'cash_daily'); fig, (ax,)=fig_axes(height=3.6)
    for j,d in enumerate(sides):
        z=x[x.direction.eq(d)].sort_values('day'); days=pd.to_datetime(z.day)
        valid=z.cash_known_intervals.eq(z.eligible_intervals)
        ax.plot(days, z.running_observed_positive_cash.where(valid)/1e6, color=COLOURS[j], label=direction(d))
        selected=pd.to_datetime(cases.loc[cases.direction.eq(d),'time'].dropna()) - pd.Timedelta(minutes=5)
        marked=days.isin(selected.dt.normalize()) & valid
        ax.scatter(days[marked], z.loc[marked,'running_observed_positive_cash']/1e6,color=COLOURS[j],s=18,zorder=3)
    ax.set(title='Notional directional cash' if asset=='Basslink' else 'Settled directional pool, before fees',ylabel='Accumulated A$ million',xlabel='Delivery date'); ax.legend(frameon=False)
    count=x.loc[x.direction.isin(sides), ['cash_known_intervals','eligible_intervals']].sum()
    r.figure(fig, f'{asset}: where the case dates fell in the cash record', f'{CONTEXT}. Dots mark selected event days with complete daily cash. The curve sums observed positive five-minute pools; incomplete days are not plotted. Known / eligible direction-intervals: {fmt(count.cash_known_intervals)} / {fmt(count.eligible_intervals)}. Parallel links share the same pool; do not add the sibling curve.', 'corridor_cash_daily','corridor_cases')
