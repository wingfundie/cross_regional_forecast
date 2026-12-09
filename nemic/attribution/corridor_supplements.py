"""One-reader acquisitions used only by the research stage, never the report renderer."""
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import urlsplit

import requests

from nemic.attribution.common import reserve
from nemic.attribution.corridor_io import WORK, digest, save_json
from nemic.common import session

GBB = 'https://www.nemweb.com.au/Reports/CURRENT/GBB/'
PRODUCTS = {
    'hydro_storage': ('Hydro Tasmania', 'https://www.hydro.com.au/docs/energyinstorage/download/EnergyInStorage-HistoricalData.xls'),
    'gas_actual': ('AEMO', GBB + 'GasBBActualFlowStorage.zip'),
    'gas_nominations': ('AEMO', GBB + 'GasBBNominationAndForecast.zip'),
    'gas_capacity': ('AEMO', GBB + 'GasBBMediumTermCapacityOutlook.csv'),
    'gas_linepack': ('AEMO', GBB + 'GasBBLinepackCapacityAdequacyFullList.zip'),
    'aer_q2_events': ('AER','https://www.aer.gov.au/system/files/2025-08/AER%20-%20Electricity%20prices%20above%20%245%2C000%20MWh%20-%20April%20to%20June%202025_0.pdf'),
}


def retrieve():
    directory = WORK / 'supplements'; directory.mkdir(parents=True, exist_ok=True)
    records = []
    with session() as client:
        client.mount('https://', requests.adapters.HTTPAdapter(max_retries=0))
        blocked = set()
        for product,(publisher,url) in PRODUCTS.items():
            path = directory / Path(urlsplit(url).path).name
            receipt = directory / (product + '.json'); host = urlsplit(url).hostname
            if receipt.is_file():
                previous = json.loads(receipt.read_text())
                if previous.get('status') in (403,429): blocked.add(host)
                if host in blocked or (path.is_file() and digest(path) == previous.get('sha256')):
                    records.append(previous); continue
            row = {'product':product,'publisher':publisher,'url':url,'received_utc':datetime.now(timezone.utc).isoformat(), 'local_file':path.name}
            if host in blocked:
                row['status'] = 'deferred: quota denial on this publisher host'
            else:
                tmp = path.with_suffix(path.suffix + '.part')
                try:
                    with client.get(url,stream=True,timeout=(15,60)) as r:
                        row.update(status=r.status_code, resolved_url=r.url, headers={k:v for k,v in r.headers.items() if k.lower() in ('content-length','content-type','etag','last-modified','retry-after')})
                        if r.status_code in (403,429): blocked.add(host)
                        if r.ok:
                            with tmp.open('wb') as f:
                                for block in r.iter_content(4 << 20):
                                    reserve(len(block)); f.write(block)
                            with tmp.open('rb') as f: first = f.read(512).strip().lower()
                            if first.startswith((b'<!doctype html',b'<html')):
                                row['status'] = 'HTML, not requested product'
                            else:
                                tmp.replace(path); row.update(bytes=path.stat().st_size, sha256=digest(path))
                except requests.RequestException as exc:
                    row['status'] = type(exc).__name__
                finally:
                    tmp.unlink(missing_ok=True)
            save_json(receipt,row); records.append(row)
    return records
