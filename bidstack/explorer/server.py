"""Single-user, loopback-only quarterly scenario workbench."""

import gzip
from hashlib import sha256
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from bidstack.contracts.assumptions import (
    AssumptionPackV2,
    as_v2,
    load_pack,
    loads_unique,
    parse_pack,
)
from bidstack.layer3.engine import (
    QuarterlyForecastEngine,
    _dispatch_setting,
    as_pack,
    read_manifest,
    resolve_predictor,
)
from bidstack.layer3.exporter import export_frames, serialize
from .static_report import render_html


def make_server(
    *,
    port=8070,
    seed=None,
    n_paths=None,
    engine=None,
    assumption_pack=None,
    predictor=None,
    include_lp_dispatch: bool | None = None,
    run_coupled_lp: bool | None = None,
    reference_manifest=None,
):
    pinned = (
        read_manifest(reference_manifest) if reference_manifest is not None else None
    )
    if seed is None:
        seed = pinned["seed"] if pinned else 42
    if n_paths is None:
        n_paths = pinned["n_paths"] if pinned else 200
    if assumption_pack is None:
        assumption_pack = pinned["assumption_pack"] if pinned else load_pack()
    initial_pack = as_pack(assumption_pack)
    if (
        isinstance(initial_pack, AssumptionPackV2)
        and include_lp_dispatch is None
        and run_coupled_lp is None
    ):
        # A legacy JSON upload must not enable dispatch on a Lean server.
        include_lp_dispatch = False
    engine = engine or QuarterlyForecastEngine()
    predictor = resolve_predictor(predictor, pinned)

    def run(pack, reference=None):
        return engine.run(
            pack,
            seed=seed,
            n_paths=n_paths,
            predictor=predictor,
            include_lp_dispatch=include_lp_dispatch,
            run_coupled_lp=run_coupled_lp,
            reference_manifest=reference,
        )

    def verified(path, expected):
        # Compare actual bytes AND sidecar with the server's pinned ID. Merely
        # checking that the sidecar matches a replacement file is insufficient.
        try:
            return (
                sha256(path.read_bytes()).hexdigest() == expected
                and path.with_suffix(".sha256").read_text().strip() == expected
            )
        except (OSError, UnicodeError):
            return False

    class Handler(BaseHTTPRequestHandler):
        def respond(
            self, payload, mime="text/html; charset=utf-8", file=None, status=200
        ):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            if len(payload) > 32768 and "gzip" in self.headers.get(
                "Accept-Encoding", ""
            ):
                payload = gzip.compress(payload, compresslevel=3, mtime=0)
                self.send_header("Content-Encoding", "gzip")
            if file:
                self.send_header(
                    "Content-Disposition", f'attachment; filename="{file}"'
                )
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            for start in range(0, len(payload), 16384):
                self.wfile.write(payload[start : start + 16384])

        def handle_request(self):
            host = "127.0.0.1:" + str(self.server.server_port)
            if (
                self.headers.get("Host") != host
                or self.headers.get("Origin", "http://" + host) != "http://" + host
            ):
                return self.send_error(403)
            route = urlsplit(self.path)
            query = parse_qs(route.query, keep_blank_values=True)
            if self.command == "POST":
                if (
                    route.path != "/run"
                    or self.headers.get_content_type() != "application/json"
                ):
                    return self.send_error(400)
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    return self.send_error(413)
                raw = loads_unique(self.rfile.read(size))
                if not isinstance(raw, dict):
                    return self.send_error(400)
                # Support both a direct pack (the original v1 API) and a
                # named envelope. Never re-parse a browser-normalized map.
                ids = {}
                if "assumption_pack" in raw:
                    raw, ids = raw["assumption_pack"], raw
                    if ids.keys() - {
                        "assumption_pack",
                        "run",
                        "reference",
                        "run_id",
                        "reference_manifest_sha256",
                    }:
                        return self.send_error(400)
                current = self.server.run_id
                reference = self.server.reference_id
                run_ids = query.get("run", []) + query.get("run_id", [])
                ref_ids = query.get("reference", []) + query.get(
                    "reference_manifest_sha256", []
                )
                for key in ("run", "run_id"):
                    if key in ids:
                        run_ids.append(ids[key])
                for key in ("reference", "reference_manifest_sha256"):
                    if key in ids:
                        ref_ids.append(ids[key])
                for key in ("If-Match", "X-Run-Id"):
                    run_ids.extend(v.strip('"') for v in self.headers.get_all(key, []))
                for key in ("X-Reference-Manifest-SHA256", "X-Reference-SHA256"):
                    ref_ids.extend(self.headers.get_all(key, []))
                if (
                    any(v != current for v in run_ids)
                    or any(v != reference for v in ref_ids)
                    or not verified(self.server.reference, reference)
                    or not verified(self.server.current, current)
                ):
                    return self.send_error(
                        409, "Stale reference or run. Reload the workbook."
                    )
                # Only the local CLI accepts a path. HTTP accepts JSON objects.
                pack = parse_pack(raw)
                dated = isinstance(pack, AssumptionPackV2)
                if (
                    ((self.server.dated or dated) and (not run_ids or not ref_ids))
                    or pack.quarter != self.server.quarter
                    or (not run_ids and current != self.server.initial_id)
                ):
                    return self.send_error(
                        409, "Missing or stale comparison IDs. Reload the workbook."
                    )
                path = run(pack, self.server.reference)
                view = render_html(path, predictor=predictor, live=True).encode()
                self.server.current = path
                self.server.dated = dated
                self.server.run_id = sha256(path.read_bytes()).hexdigest()
                self.server.view = view
                return self.respond(
                    json.dumps(
                        {"run": self.server.run_id, "reference": reference}
                    ).encode(),
                    "application/json",
                )
            path = self.server.current
            if route.path == "/":
                return self.respond(self.server.view)
            if (
                query.get("run") != [self.server.run_id]
                or not verified(path, self.server.run_id)
                or not verified(self.server.reference, self.server.reference_id)
            ):
                return self.send_error(
                    409 if route.path in ("/export", "/offline") else 404
                )
            if route.path == "/offline":
                return self.respond(
                    render_html(path, predictor=predictor).encode(), file="quarter.html"
                )
            if route.path == "/export":
                fmt, level, res, path_id = [
                    query[k][0] for k in ("format", "level", "resolution", "path")
                ]
                if fmt not in ("csv", "parquet") or level not in (
                    "entity",
                    "bucket",
                    "region",
                    "fuel",
                    "network",
                ):
                    return self.send_error(400)
                mode = query.get("vre_supply_mode", ["clip"])[0]
                frames = export_frames(
                    path,
                    resolution=res,
                    path_id=path_id,
                    predictor=predictor,
                    vre_supply_mode=mode,
                )
                return self.respond(
                    serialize(frames[level], fmt),
                    "text/csv" if fmt == "csv" else "application/octet-stream",
                    f"{level}_{'hh' if level == 'network' else res}_{int(frames[level].path_id.iloc[0])}_{mode}.{fmt}",
                )
            return self.send_error(404)

        def do_GET(self):
            try:
                self.handle_request()
            except (
                KeyError,
                ValueError,
                TypeError,
                ArithmeticError,
                RuntimeError,
            ) as exc:
                self.respond(str(exc).encode(), "text/plain; charset=utf-8", status=400)

        do_POST = do_GET

    server = HTTPServer(("127.0.0.1", port), Handler)
    try:
        pack = initial_pack
        server.quarter = pack.quarter
        server.dated = isinstance(pack, AssumptionPackV2)
        if pinned is None:
            baseline = load_pack().model_copy(update={"quarter": pack.quarter})
            if isinstance(pack, AssumptionPackV2):
                baseline = as_v2(baseline)
            server.reference = run(baseline)
            reuse = pack == baseline
        else:
            server.reference = Path(reference_manifest)
            if (pinned["seed"], pinned["n_paths"], pinned["quarter"]) != (
                seed,
                n_paths,
                pack.quarter,
            ):
                raise ValueError("reference manifest does not match run settings")
            enabled = _dispatch_setting(pack, include_lp_dispatch, run_coupled_lp)
            # A scenario can itself become a reference. Rebase its display so
            # the live POST carries the pinned ID, not an earlier ancestor.
            reuse = (
                pack == as_pack(pinned["assumption_pack"])
                and enabled
                == pinned.get(
                    "lp_dispatch_enabled", pinned.get("coupled_lp") is not None
                )
                and not pinned.get("reference_manifest_sha256")
            )
        server.reference_id = sha256(server.reference.read_bytes()).hexdigest()
        server.current = server.reference if reuse else run(pack, server.reference)
        server.run_id = server.initial_id = sha256(
            server.current.read_bytes()
        ).hexdigest()
        server.view = render_html(
            server.current, predictor=predictor, live=True
        ).encode()
        return server
    except Exception:
        server.server_close()
        raise


def serve(port=8070, **kwargs):
    with make_server(port=port, **kwargs) as server:
        print(
            f"Quarterly bid stacks at http://127.0.0.1:{server.server_port}", flush=True
        )
        server.serve_forever()


if __name__ == "__main__":
    serve()
