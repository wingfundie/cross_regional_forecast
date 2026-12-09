"""The physical network and observation rules precede any financial interpretation."""
from matplotlib.patches import FancyArrowPatch
from nemic.attribution.chapters.corridor_exhibits import NETWORK, data, fig_axes, fmt

EVIDENCE = {
    'physical_states':'Flow states by asset, direction, season and operating block', 'coverage':'Monthly binding and interval coverage',
    'spell_timing':'Onset, persistence and observed releases', 'flow_causes':'Thirty-minute signed headroom components',
    'surface':'Pressure and headroom bins, hours and eligible starts', 'cases':'Case selection and nonbinding analogues',
    'case_trace':'Five-minute case and comparison traces', 'case_pairs':'Paired case eligibility and disposition',
    'discovery_register':'Discovery leads, sources, tests and outcomes', 'suppression':'Mechanism coverage and reasons for withholding claims',
    'primary':'Frozen primary tests, uncertainty and replication decisions', 'pathways':'Matched dispatch, flow, price and cash diagnostics',
    'balance':'Matching balance and overlap', 'thresholds':'Discovery exposure thresholds', 'secondary':'Secondary mechanism diagnostics',
    'falsification':'Falsification and sensitivity results', 'pool_monthly':'Directional monthly cash, binding hours and energy',
    'pool_quarterly':'Quarter balances and asset offsets', 'pool_state_quarterly':'Exhaustive physical-state cash partition',
    'pool_reconciliation':'Reconciliation against the archival ledger', 'asset_cash_quarterly':'Signed asset contributions by quarter',
    'cash_daily':'Daily observed accumulation and coverage', 'price_band_eras':'Price-band accounting, 2022 and excluding 2022',
    'cash_tracking':'Volume, losses and two-leg tracking by quarter', 'cash_day_concentration':'Concentration on complete delivery days',
    'episode_day_concentration':'Concentration on independent onset days', 'highest_cash_episodes':'Highest observed complete cash episodes',
    'episode_cash_divergence':'Frequency and cash divergence by border', 'pec_stage_blocks':'Commissioning stages at matched clock blocks',
    'pec_daily_blocks':'Daily commissioning metering, prices and coverage', 'basslink_regulated_quarter':'First regulated Basslink quarter',
    'evidence_hashes':'Released evidence paths and checksums', 'provenance':'Native source and intermediate provenance',
}
SOURCES = [('corridor_'+key,title,'evidence/corridor_'+key+'.csv') for key,title in EVIDENCE.items()] + [
    ('corridor_protocol','Frozen corridor protocol, populations and inference gates','../../execution/congestion_attribution_v1/CORRIDOR_PROTOCOL.md'),
    ('corridor_glossary','Definitions of physical transfers and directional pools','../../GLOSSARY.md'),
    ('capabilities24','AEMO, Interconnector Capabilities, 2024','https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/congestion-information/2024/interconnector-capabilities.pdf'),
    ('terranora15','AEMO, NEM Constraint Report 2015, Terranora boundary','https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/congestion-information/historical/the-nem-constraint-report-2015.pdf'),
    ('ufls20','AEMO, Heywood under-frequency load shedding constraints fact sheet, 2020','https://www.aemo.com.au/-/media/files/initiatives/der/2020/heywood-ufls-constraints-fact-sheet.pdf'),
    ('fcas25','AEMO, Technical review of the NEM frequency control landscape, 2025','https://www.aemo.com.au/-/media/files/initiatives/engineering-framework/2025/technical-review-of-the-nem-frequency-control-landscape.pdf'),
    ('pectest','AEMO, Project EnergyConnect stage 1 and Heywood capacity release, final test program','https://www.aemo.com.au/-/media/files/stakeholder_consultation/consultations/nem-consultations/2023/project-energyconnect-stage-1-and-hic-capacity-release/pec-stage-1-and-hic---final-test-program.pdf'),
]


def render(r,ev):
    r.section('corridor-network','One regional price difference, several physical routes')
    r.p('Queensland can send power to New South Wales across QNI and Directlink in the same five minutes. Both trades face the same two regional reference prices. They need not carry power in the same direction or approach the same dispatch boundary. Victoria and South Australia present the same identification problem on Heywood and Murraylink.', 'capabilities24','corridor_protocol')
    fig,(ax,)=fig_axes(height=4.3); ax.axis('off'); ax.set(xlim=(-.4,4.4),ylim=(-.65,2.75))
    nodes={'QLD':(3.4,2.35),'NSW':(3.4,1.05),'VIC':(1.95,.55),'SA':(.3,1.5),'TAS':(1.95,-.38)}
    for a,b,rad,label,xy,style in [('QLD','NSW',.50,'QNI',(4.08,1.74),'-'),('QLD','NSW',-.50,'Directlink',(2.58,1.84),'-'),('NSW','VIC',0,'VNI',(2.82,.54),'-'),('VIC','TAS',0,'Basslink',(2.52,.02),'-'),('VIC','SA',.35,'Heywood',(.68,.56),'-'),('VIC','SA',-.35,'Murraylink',(1.44,1.46),'-'),('NSW','SA',.55,'EnergyConnect: separate commissioning sample',(1.66,2.42),'--')]:
        ax.add_patch(FancyArrowPatch(nodes[a],nodes[b],arrowstyle='-',connectionstyle=f'arc3,rad={rad}',linestyle=style,linewidth=2,color='#538188',transform=ax.transData)); ax.text(*xy,label,ha='center',fontsize=10,backgroundcolor='white')
    for region,xy in nodes.items(): ax.text(*xy,region,ha='center',va='center',color='white',weight='bold',bbox=dict(boxstyle='round,pad=.45',facecolor='#183d50',edgecolor='none'))
    r.figure(fig,'Routes between regional reference prices','Schematic, not to scale. Solid routes enter the six-link study; the dashed route is compared separately. All links are examined in both directions.', 'capabilities24','pectest')
    r.callout('mechanism','How to read a transfer','Transfer pressure is an observed incentive or imbalance, not a measured unconstrained trade. Directional headroom is the signed dispatch limit less the scheduled flow towards the named destination. Flow state records direction, loading and proximity to that boundary. A negative limit can require flow in the opposite direction. None of these quantities is the secure physical rating.', 'corridor_glossary')
    r.p('A published binding equation carries a nonzero economic marginal value in dispatch. A reported directional setter is the equation named for a directional limit. These can differ. A constraint affecting a local generator can restrict a transfer even when the regional price spread is small. A wide spread alone identifies neither the equation nor the asset.', 'corridor_protocol')
    r.p('A directional pool adds the signed settlements of the constituent assets before taking the positive part in each interval. Accumulated cash sums those interval amounts in Australian dollars. Restricted hours count time and export MWh measure energy. They are not interchangeable exposures.', 'sra','corridor_pool_reconciliation')
    cov=data(ev,'coverage').groupby('asset')[['known_intervals','eligible_intervals','binding_intervals']].sum()
    r.table('What the equation record can actually establish',f'{NETWORK}. Counts are asset-direction intervals, not unique market clocks. Unknown includes missing coverage or unmatched versions. A confirmed positive need not be the reported setter.', ['Link','Eligible','Known binding status','Unknown','Confirmed binding'],[[a,fmt(v.eligible_intervals),fmt(v.known_intervals),fmt(v.eligible_intervals-v.known_intervals),fmt(v.binding_intervals)] for a,v in cov.iterrows()],'corridor_coverage')
