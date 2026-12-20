# RRN-adjusted offer stack counterfactual and hybrid price-setter attribution

To separate generator offer repricing from demand, VRE, and interconnector quantity shifts across Q4 2026 overnights, all generator offer bands are mapped onto the Regional Reference Node price scale (`PRICEBAND / TLF`) for counterfactual stack-shift decomposition, and marginal price-setter attribution combines official AEMO `NemPriceSetter` XML archives for Oct–Nov 2026 with validated RRN bid-stack marginal-setter reconstruction for Dec 2026.

## Considered Options

- **Raw submitted station band prices without loss-factor adjustment:** Rejected because submitted band prices do not map directly onto regional RRP ($80 and $100 regime thresholds), distorting both stack-shift attribution and marginal band matching.
- **Wait for monthly NEMDE `NemPriceSetter` release for Dec 2026:** Rejected because December NEMDE archives are not published until January 2027.

## Consequences

- Every December 2026 reconstructed marginal setter carries an explicit source flag (`reconstructed_rrn_stack` vs. `aemo_nem_price_setter`) and a measured validation accuracy score benchmarked against official `NemPriceSetter` across all 61 Oct–Nov 2026 nights.
