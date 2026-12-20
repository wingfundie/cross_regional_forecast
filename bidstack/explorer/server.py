"""Single-user, loopback-only quarterly scenario workbench."""

import gzip
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from bidstack.contracts.assumptions import load_pack
from bidstack.layer3.engine import QuarterlyForecastEngine, as_pack, resolve_predictor
from bidstack.layer3.exporter import export_frames, serialize
from .static_report import render_html


def make_server(
    *,
    port=8070,
    seed=42,
    n_paths=200,
    engine=None,
    assumption_pack=None,
    predictor=None,
    run_coupled_lp=True,
):
    engine = engine or QuarterlyForecastEngine()
    predictor = resolve_predictor(predictor)

    def run(pack):
        return engine.run(
            pack,
            seed=seed,
            n_paths=n_paths,
            predictor=predictor,
            run_coupled_lp=run_coupled_lp,
        )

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
            if self.command == "POST":
                if (
                    route.path != "/run"
                    or self.headers.get_content_type() != "application/json"
                ):
                    return self.send_error(400)
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    return self.send_error(413)
                path = run(as_pack(json.loads(self.rfile.read(size))))
                view = render_html(path, predictor=predictor, live=True).encode()
                self.server.current = path
                self.server.view = view
                return self.respond(
                    json.dumps({"run": path.parent.name}).encode(), "application/json"
                )
            path = self.server.current
            if route.path == "/":
                return self.respond(self.server.view)
            query = parse_qs(route.query)
            if query.get("run") != [path.parent.name]:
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
                ):
                    return self.send_error(400)
                frames = export_frames(
                    path, resolution=res, path_id=path_id, predictor=predictor
                )
                return self.respond(
                    serialize(frames[level], fmt),
                    "text/csv" if fmt == "csv" else "application/octet-stream",
                    f"{level}_{res}_{int(frames[level].path_id.iloc[0])}.{fmt}",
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
        server.current = run(
            assumption_pack if assumption_pack is not None else load_pack()
        )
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
