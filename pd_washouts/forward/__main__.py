"""Dashboard host and offline snapshot builder."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import threading
import webbrowser

from .feed import DAYS, MON, ROOT, now, tomorrow
from .publish import OUT, publish


def generate(*args, **kwargs):
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "writer.lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt

            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return publish(*args, **kwargs)


def serve(args):
    from dash import Dash, Input, Output, State, ctx, dcc, html, no_update
    from flask import send_from_directory, abort

    app = Dash(__name__, title="Interflow · PD washout monitor", update_title=None)
    target = args.day or tomorrow()
    state = {"busy": False, "message": "Reading last saved outlook", "pointer": None}
    lock = threading.Lock()
    previous = OUT / target / "latest.json"
    if not previous.exists():
        previous = OUT / MON / "latest.json"
    if previous.exists():
        state["pointer"] = json.loads(previous.read_bytes())

    @app.server.get("/snapshot/<day>/<token>/<filename>")
    def snapshot(day, token, filename):
        if (
            not day.replace("-", "").isdigit()
            or not token.replace("-", "").isalnum()
            or filename
            not in {
                "index.html",
                "manifest.json",
                "REPORT.md",
                "forward.csv",
                "runs.csv",
                "validation.csv",
                "scores.csv",
                "profiles.csv",
                "latest.csv",
                "evidence.json.gz",
            }
        ):
            abort(404)
        return send_from_directory((OUT / day / token).resolve(), filename)

    def build(day, refs):
        def log(s):
            print(s, flush=True)
            state["message"] = str(s)

        try:
            result = generate(day, refs, args.offline, log)
            state["pointer"] = result
            log(
                f"Checked {now():%H:%M:%S} NEM · {result['pending']} pending · {result['errors']} errors"
            )
        except Exception as exc:
            log("No update · " + str(exc) + " · showing last saved data")
        finally:
            state["busy"] = False

    app.index_string = app.index_string.replace(
        "</head>",
        """<style>
    body{margin:0;background:#102c3e;color:#cce1ec;font:12px 'Segoe UI',sans-serif}
    .frame{display:flex;height:100dvh;flex-direction:column}
    .bar{display:flex;align-items:center;gap:9px;padding:8px 3vw;flex-wrap:wrap;background:#082333}
    .bar input,.bar button{background:#14394b;color:white;border:1px solid #477182;border-radius:4px;padding:4px;color-scheme:dark;font:inherit}
    .bar button{cursor:pointer;color:#8cf7df}.bar a{color:#8cf7df;margin-left:auto}
    iframe{display:block;width:100%;flex:1;min-height:0;border:0}
    @media(max-width:650px){.bar{gap:5px;font-size:11px}.bar input{width:95px}}
    </style></head>""",
    )
    app.layout = html.Div(
        className="frame",
        children=[
            html.Div(
                className="bar",
                children=[
                    html.Label("Target"),
                    dcc.Input(id="day", type="date", value=target),
                    dcc.Checklist(
                        id="roll",
                        options=[{"label": "Follow tomorrow", "value": "roll"}],
                        value=[] if args.day else ["roll"],
                        inline=True,
                    ),
                    html.Label("Stacks"),
                    *[
                        dcc.Input(id=f"ref{n}", type="date", value=d)
                        for n, d in enumerate(args.refs)
                    ],
                    html.Button("Refresh now", id="refresh"),
                    html.Span(id="progress"),
                    html.A("Save offline", id="save", download="PD_washout.html"),
                    html.A("CSV", id="file", download="latest.csv"),
                ],
            ),
            dcc.Interval(id="pulse", interval=120000),
            dcc.Interval(id="check", interval=2500),
            html.Iframe(id="desk", title="Scenario explorer", src="about:blank"),
        ],
    )

    @app.callback(
        Output("day", "value"),
        Output("day", "disabled"),
        Input("roll", "value"),
        Input("pulse", "n_intervals"),
    )
    def roll(value, n):
        return (tomorrow(), True) if value else (no_update, False)

    @app.callback(
        Output("progress", "children"),
        Output("desk", "src"),
        Output("save", "href"),
        Output("file", "href"),
        Input("refresh", "n_clicks"),
        Input("pulse", "n_intervals"),
        Input("check", "n_intervals"),
        State("day", "value"),
        State("roll", "value"),
        State("desk", "src"),
        *[State(f"ref{n}", "value") for n in range(3)],
    )
    def update(click, tick, check, day, roll, src, *refs):
        if ctx.triggered_id in (None, "refresh", "pulse"):
            with lock:
                if not state["busy"]:
                    if roll:
                        day = tomorrow()
                    try:
                        for s in (day, *refs):
                            if not s or date.fromisoformat(s).isoformat() != s:
                                raise ValueError()
                    except ValueError:
                        return "Select valid dates", no_update, no_update, no_update
                    state.update(
                        busy=True,
                        message="Checking NEMWEB…"
                        if not args.offline
                        else "Reading cache…",
                    )
                    threading.Thread(
                        target=build, args=(day, refs), daemon=True
                    ).start()
        info = state["pointer"]
        if not info:
            return state["message"], no_update, no_update, no_update
        folder = Path(info["folder"])
        url = f"/snapshot/{info['target']}/{folder.name}/"
        current = url + "index.html"
        message = state["message"]
        if sorted(x or "" for x in refs) != info["refs"] or info["target"] != day:
            message += (
                " · showing " + info["target"] + " with " + ", ".join(info["refs"])
            )
        return (
            message,
            current if current != src else no_update,
            current,
            url + "latest.csv",
        )

    if args.open:
        threading.Timer(
            1.8, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")
        ).start()
    app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--day", help="Pin a NEM trading day, YYYY-MM-DD")
    p.add_argument("--refs", nargs=3, default=DAYS)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--build", action="store_true", help="Save a snapshot and exit")
    p.add_argument("--open", action="store_true")
    p.add_argument("--port", type=int, default=8066)
    args = p.parse_args()
    if args.build:
        generate(args.day or tomorrow(), args.refs, args.offline)
    else:
        serve(args)
