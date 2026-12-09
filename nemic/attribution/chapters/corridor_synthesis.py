"""Cross-route evidence: shared clocks, mutually exclusive states and reconciled money."""
import numpy as np
import pandas as pd
from nemic.attribution.common import DIRECTIONS
from nemic.attribution.chapters.corridor_exhibits import COLOURS, CONTEXT, NETWORK, SPLITS, data, direction, fig_axes, fmt, table
from nemic.attribution.report import aud, pct

# This chapter recombines evidence introduced by the corridor and accounting chapters.
SOURCES = ()


def effects(r,ev):
    rep=data(ev,'primary'); rep=rep[rep.split.eq('replication')].sort_values(['asset','direction'])
    fig,(ax,)=fig_axes(height=5.5)
    for i,z in enumerate(rep.itertuples()):
        if pd.notna(z.effect):
            ax.plot(100*z.effect,i,'o',color=COLOURS[0]); ax.hlines(i,100*z.ci_low,100*z.ci_high,color=COLOURS[0])
        else:
            ax.text(.98,i,'not estimable',transform=ax.get_yaxis_transform(),ha='right',va='center',fontsize=8,color='#61737d')
    ax.axvline(0,ls=':',color='#435669'); ax.set(yticks=range(len(rep)),yticklabels=[a+' · '+direction(d) for a,d in zip(rep.asset,rep.direction)],xlabel='Exposed minus matched next-hour onset incidence (percentage points)', title='Frozen primary contrast, replication period'); ax.invert_yaxis()
    r.figure(fig,'The same endpoint, different physical hypotheses', 'September 2025 to June 2026. Points are matched differences; lines are 95% seven-day block-bootstrap intervals. Missing observations are not null effects. Counts and gates are shown in each asset chapter.', 'corridor_primary','corridor_balance')
    pairs=data(ev,'case_pairs')
    table(r,'case_pairs','Did the northern gas and southern protection comparisons qualify?',f'{NETWORK}. Eligible hours satisfy the event-side requirements, not just the named exposure. The contrary pool can be nonempty without a viable pair in the same clock and topology strata.',pairs,[('asset','Link'),('direction','Direction'),('case','Comparison'),('eligible_hours','Eligible event h'),('contrary_hours','Contrary h'),('time','Event'),('contrast_time','Contrary hour'),('reason','Disposition')])
    failed=pairs[pairs.time.isna() | pairs.contrast_time.isna()]
    if not failed.empty:
        table(r,'case_pairs','Nearest documented cases where the registered pair failed',f'{NETWORK}. These are case observations only, not proof that cheap fuel caused generation or that protection headroom differed. Missing times mean even a documented alternative did not qualify.',failed,[('asset','Link'),('direction','Direction'),('case','Failed comparison'),('nearest_time','Documented hour'),('nearest_contrast_time','Reference hour'),('nearest_reason','Eligibility and limits')])


def parallel_cash(r,ev):
    states=data(ev,'pool_state_quarterly'); sides=['QLDNSW','NSWQLD','VICSA','SAVIC']; x=states[states.direction.isin(sides)]
    g=x.groupby(['direction','state'],sort=False)[['positive_cash','negative_cash','eligible_intervals','cash_known_intervals']].sum(min_count=1).reset_index()
    fig,axes=fig_axes(2,height=5.6)
    for ax,pair,states in zip(axes,[sides[:2],sides[2:]], [['neither','QNI only','Directlink only','both','unknown'],['neither','Heywood only','Murraylink only','both','unknown']]):
        z=g[g.direction.isin(pair)].pivot(index='direction',columns='state',values='positive_cash').reindex(index=pair,columns=states)
        left=np.zeros(2)
        for i,kind in enumerate(states):
            val=z[kind].to_numpy(dtype=float)/1e6; ax.barh(range(2),val,left=left,label=kind,color=COLOURS[i]);left+=val
        ax.set(yticks=range(2),yticklabels=[direction(d) for d in pair],xlabel='Observed positive pool (A$ million)',title='Northern parallel paths' if pair[0]=='QLDNSW' else 'Southern parallel paths');ax.legend(frameon=False,fontsize=8,ncol=3,loc='upper center',bbox_to_anchor=(.5,-.29))
    r.figure(fig,'One dollar assigned to one parallel-path state',f'{CONTEXT}. Unknown includes the period before detailed network coverage, not cash earned on unconstrained links. Each direction partitions once, independently of whether the physical state could be observed. Cash known for {fmt(g.cash_known_intervals.sum())} of {fmt(g.eligible_intervals.sum())} direction-intervals.','corridor_pool_state_quarterly','corridor_pool_reconciliation')
    table(r,'pool_state_quarterly','Shared-border pool cash by exclusive state',f'{CONTEXT}. Positive pool and signed negative pool are distinct interval sums, in A$ million. Neither means both links had a verified nonbinding observation.',g.assign(positive=g.positive_cash/1e6,negative=g.negative_cash/1e6),[('direction','Pool'),('state','State'),('cash_known_intervals','Cash known'),('eligible_intervals','Eligible'),('positive','Positive (A$m)'),('negative','Negative (A$m)')],2)


def render(r,ev):
    r.section('corridor-synthesis','From repeated episodes to a quarter of cash')
    r.p('Three quantities can move independently: the fraction of at-risk intervals that start a spell, time spent in spells, and the money accumulated while prices differ. Onsets measure entry into a network state; they do not weight that state by duration, transferred MWh or price.', 'corridor_spell_timing','corridor_cash_daily')
    effects(r,ev); parallel_cash(r,ev)
    z=data(ev,'episode_cash_divergence')
    table(r,'episode_cash_divergence','Where episode frequency and dollars diverged',f'{NETWORK}. Settled borders only, on independent onset days with observed release and complete cash. Shares are among the covered borders, not all settlement dollars.',z,[('name','Border'),('eligible_intervals','Eligible intervals'),('any_binding_known_intervals','Known status'),('confirmed_onsets','Confirmed onsets'),('complete_cash_episodes','Complete spells'),('independent_onset_days','Onset days'),('frequency_rank','Day rank'),('cash_rank','Cash rank'),('complete_episode_positive_aud','Positive cash (A$)')])
    selected=z[z.selected.eq(True)]; hi=data(ev,'highest_cash_episodes'); largest=hi[hi.scope.eq('border') & ~hi.notional]
    table(r,'highest_cash_episodes','Highest gross complete episode on each settled border',f'{NETWORK}. Includes both directional pools once. No complete covered episode means an unknown maximum, not A$0.',largest,[('name','Border'),('complete_cash_episodes','Eligible spells'),('start','Start'),('end','End'),('intervals','Five-minute ends'),('signed_asset_gains_aud','Asset gains (A$)'),('signed_asset_offsets_aud','Asset offsets (A$)'),('positive_cash','Positive pools (A$)')])
    if not selected.empty:
        name=selected.iloc[0]['name']; cs=largest[largest.name.eq(name)&largest.start.notna()]
        if not cs.empty:
            v=cs.iloc[0]; quarter=str((pd.Timestamp(v.start)-pd.Timedelta(minutes=5)).to_period('Q')); q=data(ev,'pool_quarterly'); q=q[q.quarter.eq(quarter)&q.direction.map(lambda d:DIRECTIONS[d][0]).eq(name)]
            r.p(f'{name} had the largest rank divergence, breaking ties by absolute difference in shares. Its largest complete episode began {v.start}. Signed asset gains of {aud(v.signed_asset_gains_aud)} met offsets of {aud(v.signed_asset_offsets_aud)}. Positive directional pools accumulated {aud(v.positive_cash)} in that episode. Across both directions the entire {quarter} positive balance was {aud(q.positive_cash.sum(min_count=1))}; it includes other hours and is not an episode gain.','corridor_episode_cash_divergence','corridor_highest_cash_episodes','corridor_pool_quarterly')
    else:
        r.p('There was no qualifying divergence between independently ranked episode-day frequency and observed cash. The complete-episode denominators above are the limit of this comparison.', 'corridor_episode_cash_divergence')
    conc=data(ev,'cash_day_concentration'); c=conc[conc['sample'].eq('all') & conc.top_fraction.eq(.05)].copy(); c['share']=c.top_share.map(pct)
    table(r,'cash_day_concentration','Concentration on complete cash days',f'{CONTEXT}. Top 5% by positive cash, rounding the number of days upwards. A day with incomplete settlement is excluded. Both the top 1% and 5%, calendar 2022 and ex-2022, are in the download; independent spell-days are a separate population.',c,[('direction','Direction'),('known_days','Known days'),('eligible_days','Eligible days'),('top_days','Top days'),('share','Share of observed positive cash')])
    bands=data(ev,'price_band_eras'); bands=bands[~bands.notional]; bg=bands.groupby(['sample','price_band'])[['eligible_intervals','cash_known_intervals','positive_cash','negative_cash','metered_export_mwh']].sum(min_count=1).reset_index(); bg['positive']=bg.positive_cash/1e6; bg['negative']=bg.negative_cash/1e6
    table(r,'price_band_eras','Scarcity-priced intervals and ordinary energy',f'{CONTEXT}. Whole pools across six settled directions, each counted once before applying any unit entitlement. Above A$300/MWh means either endpoint exceeded the strike. Price at the strike has no cap excess.',bg,[('sample','Period'),('price_band','Endpoint prices'),('eligible_intervals','Eligible direction-intervals'),('cash_known_intervals','Cash known'),('positive','Positive (A$m)'),('negative','Negative (A$m)'),('metered_export_mwh','Export MWh')])
    r.p('For a fixed MW, the destination-minus-origin swap equals the difference of the two prices clipped above at A$300/MWh plus the signed difference of their excesses. A residue unit, by contrast, depends on observed conditional export volume, losses, settlement allocation and its dated entitlement. Multiplying a spread by a fixed MW is not a hedge return. The tracking register reports metered energy and losses alongside the residual; it does not price the lost MWh at an invented rate.', 'corridor_cash_tracking','corridor_price_band_eras')
    r.p('The monthly and quarterly ledgers retain binding hours, metered export MWh, gross positive and signed negative dollars and gross cash per unit. The asset ledger also counts intervals with a positive price spread but nonpositive signed asset cash. These figures explain why a border can pay less even when its regional spread widens.', 'corridor_pool_monthly','corridor_pool_quarterly','corridor_asset_cash_quarterly','corridor_episode_day_concentration')
