"""A change of settlement regime is not an extra season in a physical-link panel."""
import pandas as pd
from nemic.attribution.chapters.corridor_exhibits import COLOURS, data, fig_axes, fmt, table

SOURCES = [('bass_decision','AER, Basslink determination 2025–30, final conversion decision','https://www.aer.gov.au/industry/registers/determinations/basslink-determination-2025-30/final-decision-basslink-conversion'),('electranet_apr25','ElectraNet, first stage of electricity interconnector turned on, 11 April 2025','https://electranet.com.au/news/first-stage-of-critical-electricity-interconnector-turned-on/')]


def render(r,ev):
    r.section('corridor-basslink-regulated','Basslink after regulation: the first settled quarter')
    r.p('A July–September 2026 payment is a settlement observation. Before July, the reconstruction follows the cable meter and regional prices and is not an auction distribution. A change between the two samples would combine dispatch, prices and different settlement rules; it cannot measure the effect of regulation in isolation.', 'bass_decision','corridor_protocol')
    table(r,'basslink_regulated_quarter','Gross settled cash in the first regulated quarter','July to September 2026 only. A$ before fees. The unit cash uses the observed quarter entitlement, not a continuation of a pre-regulation notional.',data(ev,'basslink_regulated_quarter'),[('direction','Direction'),('observed_intervals','Observed intervals'),('expected_intervals','Eligible intervals'),('settled_pool_aud','Gross pool (A$)'),('gross_settled_aud_per_unit','Gross A$/unit')],2)
    r.section('corridor-energyconnect','EnergyConnect: a new path through the southern network')
    r.p('A transfer from NSW into SA can supply additional SA demand or replace an import previously carried from Victoria. Distinguishing these requires all three metered paths into SA on the same clock; VNI is a fourth observation that can show where Victorian supply went. No missing path is inferred from a balance.', 'corridor_pec_stage_blocks','pectest')
    r.p('ElectraNet identified first-stage transfer capability as operating by 11 April 2025, within the earlier six-link study. That announcement is not the interval of a hold-point release. The dedicated sample below is 1 October to 22 November 2026. Its observed milestones are not evidence that every preceding incumbent observation came from an unchanged network.', 'electranet_apr25','corridor_review')
    z=data(ev,'pec_stage_blocks'); cols=[('milestone','Last documented milestone'),('clock_block','Block'),('usable_days','Joint days'),('eligible_days','Eligible days'),('joint_intervals','Joint intervals'),('eligible_intervals','Eligible intervals'),('pec_nsw_to_sa_mw','PEC NSW to SA'),('vni_vic_to_nsw_mw','VNI VIC to NSW'),('heywood_vic_to_sa_mw','Heywood VIC to SA'),('murraylink_vic_to_sa_mw','Murraylink VIC to SA'),('net_sa_import_across_three_metered_paths_mw','Three-path SA import')]
    table(r,'pec_stage_blocks','Transfer at the same clock block across commissioning stages','1 October to 22 November 2026. Means on the joint interval intersection, in MW. Negative values are transfers opposite to each heading. Compare rows within a clock block; the stages have unequal durations.',z,cols)
    table(r,'pec_stage_blocks','Endpoint prices during the same stages','1 October to 22 November 2026. Arithmetic means in A$/MWh on the joint intersection. A higher SA price does not establish a change in the dispatch envelope.',z,[('milestone','Milestone'),('clock_block','Block'),('joint_intervals','Joint intervals'),('sa_price_aud_mwh','SA'),('vic_price_aud_mwh','VIC'),('nsw_price_aud_mwh','NSW')])
    daily=data(ev,'pec_daily_blocks'); grid=pd.date_range('2026-10-01','2026-11-22')
    dates=pd.to_datetime(daily.day); weights=daily.joint_intervals; den=weights.groupby(dates).sum()
    fig,axes=fig_axes(2,height=6)
    for ax,fields,unit in [(axes[0],cols[6:],'Metered MW'),(axes[1],[(f'{k.lower()}_price_aud_mwh',k) for k in ('NSW','VIC','SA')],'A$/MWh')]:
        for i,(field,label) in enumerate(fields):
            values=(daily[field]*weights).groupby(dates).sum(min_count=1).div(den.where(den.gt(0))).reindex(grid)
            ax.plot(grid,values,color=COLOURS[i],lw=1.5,label=label)
        ax.set_ylabel(unit);ax.axhline(0,lw=.7,color='#72818a');ax.legend(frameon=False,ncol=3,fontsize=8)
    axes[0].set_title('Jointly observed transfers and regional prices');axes[1].set_xlabel('Delivery day')
    r.figure(fig,'Redistribution versus additional imports into SA',f'1 October to 22 November 2026. Daily means weighted by jointly observed five-minute intervals: {fmt(weights.sum())} usable of {fmt(daily.eligible_intervals.sum())}. A gap is missing observation, not a zero transfer. Three-path SA import excludes VNI.', 'corridor_pec_daily_blocks')
    r.callout('context','What the meter cannot settle','A change in one route offset by an opposite change elsewhere is redistribution on the observed meters. A fixed-dispatch loop allocation is a different financial calculation. This study does not invent a PEC auction cash flow from a physical transfer times the NSW–SA price difference.', 'corridor_pec_daily_blocks','corridor_protocol')
