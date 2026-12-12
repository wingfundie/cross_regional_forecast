"""In-memory checks for orchestration, controls and the offline evidence reader."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from pd_washouts import network, publish, stages, summary
from pd_washouts.native import dump


class CampaignChecks(unittest.TestCase):
    def test_control_reuse_same_clock_and_region_only(self):
        def block(day, event="", region="QLD1", time="15:30:00", gap=False):
            return dict(day=day, region=region, target=day+" "+time, n_dispatch=6,
                        outcome="early" if event else "quiet", revision_gap=gap,
                        event_id=event, first_pd=330 if event else 60, peak_pd=340 if event else 80,
                        dispatch_mean=55)
        data=[block("2026-12-05"),block("2026-12-06","a"),block("2026-12-07"),
              block("2026-12-08","b"),block("2026-12-09",gap=True),
              block("2026-12-10","c"),block("2026-12-10",region="NSW1"),
              block("2026-12-10",time="13:30:00")]
        result=stages.controls(data)
        self.assertEqual([r["day"] for r in result],["2026-12-05","2026-12-07","2026-12-07"])
        self.assertFalse(data[4].get("is_control"))

    def test_common_units_only(self):
        def movement(t,unit,delta,valid=True):
            return dict(region="NSW1",day=t, target=t, anchor="first", direction="GEN",duid=unit,
                        released=delta, redistributed=delta, new_offered=0, removed_offered=0,
                        portfolio="test",technology="gas",before_low=0,after_low=delta,
                        before_low_limited=0,after_low_limited=delta,participant_match=True,
                        before_participant_match=valid,bidmove="matched")
        e=dict(movements=[movement("a","A",80),movement("b","A",10),
                          movement("a","B",20),movement("a","C",100,False)],
               blocks=[dict(region="NSW1",target="a",event_id="1")],
               controls=[dict(region="NSW1",target="b",control_for="a")])
        summary.comparison(e)
        self.assertEqual(e["portfolios"][0]["released"],100)
        self.assertEqual(e["pairs"][0]["duids"],1)
        self.assertEqual(e["contrast"][0]["difference"],70)
        self.assertIsNone(e["portfolios"][0]["target_delta"])

    def test_native_reader_long_record_and_truncation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"day.json.gz"
            records=dict(revisions=[dict(changed=True,prospective=True,reason="line\n,\u00e9"*230000),
                                    dict(changed=True,prospective=False)],issues=[],movements=[],stacks=[])
            dump(p,records)
            kept=publish.compact_day(p,{k:len(v) for k,v in records.items()})
            self.assertEqual(kept["revisions"],records["revisions"][:1])
            with self.assertRaises(ValueError):
                publish.compact_day(p,dict(revisions=1,issues=0,movements=0,stacks=0))
            p.write_bytes(p.read_bytes()[:-10])
            with self.assertRaises((OSError,ValueError,EOFError)):
                list(publish.day_records(p))

    def test_filter_uses_delivery_not_last_change(self):
        with tempfile.TemporaryDirectory() as d, patch.object(network,"CACHE",Path(d)):
            path=Path(d)/"PUBLIC_PREDISPATCHIS_202612041300_123.zip"
            with ZipFile(path,"w") as z:
                z.writestr(path.stem+".CSV",
                    'I,PREDISPATCH,CONSTRAINT_SOLUTION,5,CONSTRAINTID,DATETIME,LASTCHANGED\n'
                    'D,PREDISPATCH,CONSTRAINT_SOLUTION,5,"a,a","2026/12/05 19:00:00","2026/12/04 12:31:00"\n'
                    'D,PREDISPATCH,CONSTRAINT_SOLUTION,5,b,"2026/12/05 19:30:00","2026/12/05 19:00:00"\n')
            projected=network.projection("PD",[path],{"2026-12-05 19:00:00"},set())
            with ZipFile(projected[0]) as z:
                data=z.read(z.namelist()[0])
            self.assertIn(b'"a,a"',data)
            self.assertNotIn(b'19:30:00',data)

    def test_week_uses_daily_payout_and_strict_thresholds(self):
        e=dict(blocks=[],daily=[])
        for region in ("NSW1","QLD1"):
            for day in stages.DAYS:
                e["daily"].append(dict(day=day,region=region,pd_avg=310,actual_avg=240,
                                       pd_cap=5,actual_cap=1,cap_impact=4,day_impact=70))
                for first,peak in [(300,50),(310,300),(315,299)]:
                    e["blocks"].append(dict(region=region, first_pd=first, dispatch_max=peak, n_dispatch=6))
        week=summary.daily_impact(e)
        for r in week:
            self.assertEqual((r["hits"],r["full_fades"],r["lost"],r["days_6_11"]),(14,7,28,8))

    def test_order_needs_timed_changes_for_all_units_and_terminal_support(self):
        b=dict(day="2026-12-06",region="NSW1",target="2026-12-06 19:00:00",first_pd=400,
               first_issue="2026-12-05 12:32:10",cap_impact=50,dispatch_mean=50,dispatch_max=60,
               durable_washout_issue="2026-12-06 10:00:00",washout_terminal_supported=True)
        def unit(duid):
            return dict(duid=duid,technology="coal",portfolio="P",target=b["target"],direction="GEN",
                        region=b["region"],released=10,redistributed=20,new_offered=1,removed_offered=0,
                        offer_time="2026-12-06 17:30:00")
        units={k:unit(k) for k in ("U1","U2")}
        lookup={(b["region"],b["target"]):units}
        e=dict(blocks=[b],fundamentals=[],revisions=[
                    dict(**units[k],participant_verified=(k=="U1")) for k in units])
        def order():
            summary.event_tables(e,lookup)
            return e["exceedances"][0]["repricing_order"]
        self.assertIsNone(order())
        e["revisions"][1]["participant_verified"]=True
        self.assertEqual(order(),"after")
        e["revisions"][0]["offer_time"]="2026-12-06 08:00:00"
        self.assertEqual(order(),"before")
        b["washout_terminal_supported"]=False
        self.assertIsNone(order())
        self.assertIsNone(e["event_days"][0]["gas_released"])
        self.assertEqual(e["event_portfolios"][0]["released"],20)
