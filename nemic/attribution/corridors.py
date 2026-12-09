"""Historical corridor research, separate acquisition, cached panel and comparison stages."""
import argparse

from nemic.attribution.common import MONTHS
from nemic.attribution.corridor_io import NETWORK, WORK, checkpoint, sources, writer


def month_tables(month):
    from nemic.attribution.corridor_market import cash, endpoints, physical, stack
    physical_rows = physical(month)
    pools, assets = cash(month, physical_rows)
    yield 'physical', physical_rows
    yield 'pools', pools
    yield 'signed_assets', assets
    if month in NETWORK:
        from nemic.attribution.corridor_equations import observations
        yield 'endpoints', endpoints(month)
        units, exclusions = stack(month)
        yield 'units', units
        yield 'unit_exclusions', exclusions
        yield from observations(month, physical_rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--step', choices=['sources','panel','compare','all'], default='all')
    step = parser.parse_args(argv).step
    with writer():
        if step in ('sources','all'):
            from nemic.attribution.corridor_supplements import retrieve
            retrieve()
            sources()
        if step in ('panel','all'):
            if not (WORK / 'sources.json').exists():
                raise FileNotFoundError('Run corridors --step sources before panel')
            for month in MONTHS:
                checkpoint(month, month_tables)
        if step in ('compare','all'):
            from nemic.attribution.corridor_comparison import compare
            compare()
