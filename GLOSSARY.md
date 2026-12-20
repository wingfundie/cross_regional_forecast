# NEM wholesale transfers and overnight regimes

A physical link carries power between two endpoints. Parallel links can serve one operating border and contribute to the same financial entitlement. Regional overnight price regimes classify sustained overnight clearing outcomes across QLD1, NSW1 and VIC1.

## Language

### Cross-regional transfers

**Transfer pressure**: An observed supply imbalance or price incentive across the endpoints. It is not an observation of how much would have traded without the network restriction.

**Directional headroom**: The reported dispatch limit in a named direction minus scheduled flow signed towards its destination, in MW. A negative directional limit requires flow in the opposite direction; a dispatch limit is not a physical rating.

**Published binding equation**: A dispatched equation with a nonzero economic marginal value. Linking it to a direction also requires the effective version, inequality orientation and signed interconnector coefficient.

**Reported directional setter**: The equation AEMO names for a directional limit. It need not have a nonzero marginal value.

**Flow state**: The direction and level of the scheduled transfer and its proximity to the dispatch boundary. A counter-price flow or a wide price difference alone does not establish economic binding.

**Directional pool**: Signed asset settlements aggregated under the applicable rules before taking the positive residue. An asset contribution is not an SRA unit.

**Accumulation**: The running sum of five-minute cash in Australian dollars. Restricted time accumulates in hours; delivered energy accumulates in MWh.

### Overnight price regimes

**Overnight block**: The eight-hour window from 22:05 to 06:00 in fixed NEM time (UTC+10), labelled by its evening start date.
_Avoid_: Off-peak, local-time night, morning-dated night

**Low overnight**: A regional **Overnight block** whose arithmetic mean five-minute spot price is below $80/MWh.

**Spike-masked overnight**: A regional **Overnight block** whose arithmetic mean five-minute spot price is at or above $80/MWh while its median five-minute spot price remains below $80/MWh.

**High overnight**: A regional **Overnight block** in which at least 75% of five-minute intervals clear above $100/MWh and the block mean exceeds $100/MWh.

**Neutral overnight**: A regional **Overnight block** that qualifies as neither a **Low overnight** nor a **High overnight**.

**Near-low overnight**: A **Neutral overnight** whose arithmetic mean five-minute spot price is at least $80/MWh and below $85/MWh.

**Sub-$85 overnight**: A regional **Overnight block** whose arithmetic mean five-minute spot price is below $85/MWh, combining **Low overnight** and **Near-low overnight** blocks.

**Sub-block**: One of three intra-night segments within an **Overnight block**: late-evening unwind (22:05–23:30), deep trough (23:35–04:30), and early-morning ramp (04:35–06:00) in fixed NEM time.

**Forced inflow**: A **Flow state** in which a negative directional limit or a **Published binding equation** forces power into a region despite low or counter-price incentives.
_Avoid_: Unconstrained import, normal inflow

**Trapped surplus**: A **Flow state** in which zero or tight export **Directional headroom** under a **Published binding equation** prevents a low-priced region from exporting excess generation to a higher-priced neighbour.
_Avoid_: Export shortfall, import congestion

**RRN-adjusted offer stack**: A region's merit-order supply curve whose generator band prices are scaled by transmission loss factors onto the Regional Reference Node price basis so offer bands compare directly to spot RRP.

**Stack shift**: The component of an overnight price change caused by generators moving offered price bands or re-allocating MW across price bands relative to a reference stack at the same net thermal demand.
_Avoid_: Demand drop, movement along the stack
