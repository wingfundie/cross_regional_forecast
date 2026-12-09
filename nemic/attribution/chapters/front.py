"""Reader's edition: lead with a physical counterexample, then bound the inference."""
from datetime import date
from html import escape

from reports.interregional_valuation_research_v3.report_theme import metric
from nemic.attribution.chapters.corridor_exhibits import data, fmt
from nemic.attribution.report import aud, pct


def render(r, ev):
    title = 'The binding link is not always the paying link'
    dek = 'Six Australian interconnectors, and the difference between power wanted, power scheduled and money settled.'
    clock = data(ev, 'discovery_trace', 'Directlink', 'QLDNSW')
    case = clock.loc[clock['sample'].eq('event') & clock.case.eq('discovery: discordant spread') & clock.minutes.eq(0)].iloc[0]
    when = date.fromisoformat(case.time[:10]).strftime('%d %B %Y').lstrip('0')
    opening = (f'At {case.time[11:16]} NEM time on {when}, a megawatt-hour in New South Wales was worth '
               f'{aud(case.destination_price, 2)} at the regional reference price. In Queensland the price was {aud(case.origin_price, 2)}. '
               f'QNI was scheduled to deliver {fmt(case.other_route_flow)} MW south into the dearer market. Directlink, facing exactly the same prices, '
               f'was scheduled to carry {fmt(-case.flow)} MW north. Its southbound dispatch limit was negative: even zero southbound flow would not have met it. '
               + r.cite('corridor_discovery_trace'))
    meaning = (f'Directlink had a confirmed binding equation, but contributed {aud(case.signed_asset_cash)} to the Queensland-to-NSW settlement. '
               f'The two links together earned {aud(case.positive_cash)} in that direction in five minutes. The price difference identifies which region valued power more; '
               'it does not identify which line could deliver another megawatt or which line earned the money. This interval was selected for its unusually wide spread, not as a typical trading hour. '
               + r.cite('corridor_discovery_days', 'corridor_discovery_trace', 'sra'))

    coverage = data(ev, 'coverage'); known = coverage.known_intervals.sum(); eligible = coverage.eligible_intervals.sum()
    causes = data(ev, 'flow_causes').groupby('cause_class').onsets.sum()
    primary = data(ev, 'primary'); rep = primary[primary.split.eq('replication')]
    gas = data(ev, 'pathways', 'QNI', 'QLDNSW'); gas = gas[gas.split.eq('replication') & gas.contrast.eq('primary')].set_index('endpoint')
    gen, flow = gas.loc['s_change_output_gas'], gas.loc['flow_growth_mw']
    bands = data(ev, 'price_band_eras')
    ordinary = bands[bands['sample'].eq('ex-2022') & ~bands.notional]
    above = ordinary[ordinary.price_band.eq('above 300')]
    findings = [
        f'A link can run out of room without an import surge. Of {fmt(causes.sum())} observed starts of binding across the six links, growth in scheduled flow was the dominant change in {fmt(causes["flow-led"])}. In {fmt(causes["limit-led"])} it was a fall in the reported limit instead. These are half-hour changes before confirmed starts, not estimates of unmet demand. ' + r.cite('corridor_flow_causes'),
        f'More Queensland gas generation did not mean more exports. In September 2025 to June 2026, {fmt(flow.matched_hours)} southbound QNI hours on evenings when Brisbane gas was cheaper than Sydney gas could be matched to comparison hours. Queensland gas output grew by {fmt(gen.exposed_mean)} MW versus {fmt(gen.control_mean)} MW in the comparisons. Yet the average half-hour change in southbound flow was a fall of {fmt(-flow.exposed_mean)} MW in the first group and a rise of {fmt(flow.control_mean)} MW in the second. The extra generation need not have been serving NSW. ' + r.cite('corridor_pathways', 'corridor_primary'),
        f'The expensive hours mattered without paying for the whole quarter. Over October 2021 to June 2026 excluding 2022, at least one endpoint cleared above A$300/MWh in {pct(above.eligible_intervals.sum()/ordinary.eligible_intervals.sum())} of five-minute observations across the six settled directions. Those observations accounted for {pct(above.positive_cash.sum()/ordinary.positive_cash.sum())} of positive pool cash. A price spike matters only to the extent it coincides with a paying transfer. ' + r.cite('corridor_price_band_eras'),
    ]
    no_match = int(rep.matched_hours.eq(0).sum()); failed = int((rep.matched_hours.gt(0) & ~rep.replicated).sum())
    scope = (f'Of {len(rep)} proposed links between regional conditions and a new binding episode, {failed} yielded a matched comparison without meeting the replication tests; '
             f'{no_match} lacked comparable hours. A failed comparison is not a finding of no effect. A verified restriction can establish what limited transfer at a particular time '
             'even when the available days cannot establish what usually brought it there. ' + r.cite('corridor_primary', 'corridor_protocol'))
    metrics = [('Network study', 'Sep 2024 to Jun 2026', 'Six physical links, both directions'), ('Replication', 'Sep 2025 to Jun 2026', 'Same months as the discovery period'), ('Known status', pct(known/eligible), 'Share of asset-direction intervals with verified status'), ('Cash context', 'Oct 2021 to Jun 2026', 'Positive directional pools before fees')]
    html = ['<header class="masthead"><div class="brand"><strong>Interflow</strong><span>Electricity market research</span></div><div class="dateline">Australian National Electricity Market</div></header>', f'<header class="hero-band"><h1>{escape(title)}</h1><p>{escape(dek)}</p></header>', '<div class="metrics">'+''.join(metric(*m) for m in metrics)+'</div>', '<section class="summary"><h2>Two transfers at the same price</h2>'+''.join('<p>'+escape(p)+'</p>' for p in (opening, meaning))+'</section>', '<section class="front"><div><h2>Principal findings</h2><ol>'+''.join('<li>'+escape(t)+'</li>' for t in findings)+'</ol></div><aside class="research-note"><h3>What the evidence can establish</h3><p>'+escape(scope)+'</p></aside></section>']
    md = ['# '+title, dek, ' · '.join(f'{a}: {b}' for a,b,_ in metrics), '## Two transfers at the same price', opening, meaning, '## Principal findings', '\n'.join(f'{i}. {t}' for i,t in enumerate(findings,1)), scope]
    r.findings[:] = findings
    return title, html, md
