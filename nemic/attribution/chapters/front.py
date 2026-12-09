"""Executive synthesis of the frozen corridor comparisons, separate from appendix findings."""
from html import escape
import pandas as pd
from reports.interregional_valuation_research_v3.report_theme import metric
from nemic.attribution.chapters.corridor_exhibits import data, direction, fmt
from nemic.attribution.chapters.corridor_routes import PRESSURE
from nemic.attribution.report import aud, pct


def render(r, ev):
    title='What made the transfer bind?'
    dek='From regional demand and generation to physical interconnector flow, dispatch limits and settled cash in Australia’s National Electricity Market.'
    rep=data(ev,'primary'); rep=rep[rep.split.eq('replication')].sort_values(['asset','direction']); passed=rep[rep.replicated.eq(True)]
    lead=f'{len(passed)} of {len(rep)} registered link-direction contrasts passed the replication gates. '
    if len(passed):
        lead+='The qualifying comparisons were '+ '; '.join(f'{v.asset}, {direction(v.direction)} ({PRESSURE.get(v.exposure,v.exposure)}; {v.effect*100:+.2f} percentage points)' for v in passed.itertuples())+'. They are historical associations in next-hour onset incidence, not the effect of an intervention.'
    else:
        lead+='The comparisons did not establish a recurring change in next-hour binding incidence under the required coverage, matching, balance and uncertainty tests. That is a limit on attribution, not evidence that demand and generation never affected transfer.'
    lead+=' '+r.cite('corridor_primary')
    cov=data(ev,'coverage'); eligible=cov.eligible_intervals.sum(); known=cov.known_intervals.sum(); hits=cov.binding_intervals.sum(); money=data(ev,'pool_quarterly'); settled=money[~money.notional]
    findings=[f'Across six incumbent links from September 2024 to June 2026, {fmt(hits)} asset-direction intervals carried confirmed economic binding. Status was known for {fmt(known)} of {fmt(eligible)} five-minute direction-intervals. Parallel paths can share the same price spread and have different binding observations. '+r.cite('corridor_coverage','corridor_physical_states')]
    failed=rep[~rep.replicated.eq(True)]
    if len(failed):
        # Most matched observations among non-replicated contrasts; ties are alphabetical.
        x=failed.sort_values(['matched_hours','asset','direction'],ascending=[False,True,True]).iloc[0]
        change=fmt(100*x.effect,2)+' percentage points' if pd.notna(x.effect) else 'not estimable'
        findings.append(f'The non-replicated contrast with the most matched replication hours was {x.asset}, {direction(x.direction)}: {fmt(x.matched_hours)} hours and an incidence difference of {change}. {x.mechanism_status.capitalize()}. '+r.cite('corridor_primary'))
    alloc=settled[['signed_asset_gains_aud','signed_asset_offsets_aud','positive_cash','negative_cash']].sum(min_count=1)
    findings.append(f'Over October 2021 to June 2026, the six settled directional pools contained {aud(alloc.positive_cash/1e6,1)} million of positive interval cash and {aud(alloc.negative_cash/1e6,1)} million on negative intervals. Signed constituent gains ({aud(alloc.signed_asset_gains_aud/1e6,1)} million) and offsets ({aud(alloc.signed_asset_offsets_aud/1e6,1)} million) enter before the positive part is taken. Pre-regulation Basslink is excluded. '+r.cite('corridor_pool_quarterly','corridor_pool_reconciliation'))
    metrics=[('Network study','Sep 2024 to Jun 2026','Six incumbent physical links'),('Replication','Sep 2025 to Jun 2026',f'{len(rep)} directional hypotheses'),('Known status',pct(known/eligible),'Share of eligible asset-direction intervals'),('Cash context',f'{settled.quarter.nunique()} quarters','Six settled directions; Basslink separate')]
    reading='Start with the two-sided physical transfer. A rising flow can consume headroom at a stable limit; a falling limit can consume it without any increase in flow. Trace the equation before describing a bind, then follow the signed settlements into the directional pool.'
    html=['<header class="masthead"><div class="brand"><strong>Interflow</strong><span>Electricity market research</span></div><div class="dateline">Australian National Electricity Market</div></header>',f'<header class="hero-band"><h1>{escape(title)}</h1><p>{escape(dek)}</p></header>', '<div class="metrics">'+''.join(metric(*m) for m in metrics)+'</div>', f'<section class="summary"><h2>The imbalance and the boundary</h2><p>{escape(lead)}</p></section>', '<section class="front"><div><h2>Principal findings</h2><ol>'+''.join('<li>'+escape(t)+'</li>' for t in findings)+'</ol></div><aside class="research-note"><h3>Reading the evidence</h3><p>'+escape(reading)+'</p></aside></section>']
    md=['# '+title,dek,' · '.join(f'{a}: {b}' for a,b,_ in metrics),'## The imbalance and the boundary',lead,'## Principal findings','\n'.join(f'{i}. {t}' for i,t in enumerate(findings,1)),reading]
    r.findings[:]=findings
    return title,html,md
