# /// script
# requires-python = ">=3.10"
# dependencies = ["jinja2>=3.1", "jsonschema>=4.18"]
# ///
"""Render a report from JSON.

    python render.py report  input.json -o report.html [--plotly plotly.min.js]
    python render.py results input.json -o results.html [--pdf results.pdf]

The input is checked against schema/<kind>.schema.json before anything is written.
In text, _{...} makes a subscript and ^{...} a superscript.
"""
import argparse
import copy
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import jinja2
import jsonschema
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent
KINDS = ("report", "results")
# Text used in attributes, in the page title or by scripts: it stays plain.
PLAIN = {"lang", "type", "kind", "align", "shade", "axis", "x_label", "off_scale_label", "figure"}
PLOTLY_TAG = re.compile(r'<script src="https://[^"]*plotly[^"]*"></script>')
BROWSERS = ("google-chrome", "chrome", "chromium", "chromium-browser", "msedge", "microsoft-edge")


class InputError(Exception):
    """Something the user can fix; the message says what and where."""


def _refuse_constant(name):
    raise InputError(f"{name} is not a valid JSON number: leave the point out")


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=_refuse_constant)
    except OSError as error:
        raise InputError(f"cannot read {path}: {error.strerror}") from error
    except json.JSONDecodeError as error:
        raise InputError(f"{path} is not valid JSON: {error.msg} at line {error.lineno}, column {error.colno}") from error
    except InputError as error:
        raise InputError(f"{path}: {error}") from error


def _same_length(where, found, what, expected, reference):
    if found != expected:
        raise InputError(f"{where}: found {found} {what}, expected {expected}, as many as {reference}")


def check(kind, data):
    """Raise InputError if `data` does not fit the template `kind`."""
    schema = json.loads((ROOT / "schema" / f"{kind}.schema.json").read_text(encoding="utf-8"))
    error = jsonschema.exceptions.best_match(jsonschema.Draft202012Validator(schema).iter_errors(data))
    if error:
        where = error.json_path.removeprefix("$").removeprefix(".") or "input"
        raise InputError(f"{where}: {error.message[:300]}")
    # What a schema cannot say: lists that must have the same length.
    for i, section in enumerate(data["sections"]):
        for j, block in enumerate(section["blocks"]):
            where = f"sections[{i}].blocks[{j}]"
            if block["type"] == "table":
                for k, row in enumerate(block["rows"]):
                    _same_length(f"{where}.rows[{k}]", len(row["cells"]), "cells", len(block["columns"]), "columns")
            elif block["type"] == "chart":
                for k, row in enumerate(block["rows"]):
                    _same_length(f"{where}.rows[{k}]", len(row["points"]), "points", len(block["legend"]), "legend")
            elif block["type"] == "panels":
                for k, item in enumerate(block["items"]):
                    for name in ("points", "curve"):
                        if item[name]:
                            _same_length(f"{where}.items[{k}].{name}.y", len(item[name]["y"]), "values", len(item[name]["x"]), "x")


def _shaded(data):
    """Write every table cell of the report as {text, shade}."""
    data = copy.deepcopy(data)
    for section in data["sections"]:
        for block in section["blocks"]:
            if block["type"] == "table":
                for row in block["rows"]:
                    row["cells"] = [c if isinstance(c, dict) else {"text": c, "shade": ""} for c in row["cells"]]
    return data


def _rich(value):
    """Escape every text, then turn _{...} and ^{...} into subscripts and superscripts."""
    if isinstance(value, dict):
        return {k: v if k in PLAIN else _rich(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_rich(v) for v in value]
    if isinstance(value, str) and ("_{" in value or "^{" in value):
        text = re.sub(r"_\{([^{}]*)\}", r"<sub>\1</sub>", str(escape(value)))
        return Markup(re.sub(r"\^\{([^{}]*)\}", r"<sup>\1</sup>", text))
    return value


def render(kind, data, plotly=None):
    """The HTML page of `data`; `plotly` is the text of plotly.min.js, to embed it for offline use."""
    check(kind, data)
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(ROOT / "templates"), autoescape=True,
                             undefined=jinja2.StrictUndefined)
    if kind == "report":
        data = _shaded(data)
    page = env.get_template(f"{kind}.html").render(**{**_rich(data), "title": data["title"]})
    if plotly is not None:
        if kind != "report":
            raise InputError("--plotly is only for the report: the results page does not use Plotly")
        script = "<script>" + plotly.replace("</script", "<\\/script") + "</script>"
        page, count = PLOTLY_TAG.subn(lambda _: script, page)
        if count != 1:
            raise InputError(f"templates/report.html must load Plotly with one script tag, found {count}")
    return page


def find_browser():
    for name in BROWSERS:
        if path := shutil.which(name):
            return path
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        for tail in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            path = Path(os.environ.get(variable, "")) / tail
            if variable in os.environ and path.is_file():
                return str(path)
    raise InputError("no Chrome, Chromium or Edge found to print the PDF: give its path with --browser")


def print_pdf(page, pdf, browser=None):
    page, pdf = Path(page).resolve(), Path(pdf).resolve()
    command = [browser or find_browser(), "--headless", "--disable-gpu", "--no-pdf-header-footer",
               "--virtual-time-budget=10000", f"--print-to-pdf={pdf}", page.as_uri()]
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        command.insert(1, "--no-sandbox")  # Chrome refuses its sandbox to root, as in containers
    before = pdf.stat().st_mtime_ns if pdf.exists() else None
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise InputError(f"the browser could not print {pdf}: {error}") from error
    if not pdf.exists() or pdf.stat().st_mtime_ns == before:
        raise InputError(f"the browser wrote no {pdf} (exit code {done.returncode}): {done.stderr.strip()[-300:]}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="render.py", description="Render a report from JSON.")
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("input", help="JSON file")
    parser.add_argument("-o", "--output", required=True, help="HTML file to write")
    parser.add_argument("--plotly", help="plotly.min.js to embed in the report, so that it works offline")
    parser.add_argument("--pdf", help="also print the results page to this PDF")
    parser.add_argument("--browser", help="Chrome, Chromium or Edge executable for --pdf")
    args = parser.parse_args(argv)
    try:
        if args.pdf and args.kind != "results":
            raise InputError("--pdf is only for the results page: the report is made for the screen")
        plotly = None
        if args.plotly:
            try:
                plotly = Path(args.plotly).read_text(encoding="utf-8")
            except OSError as error:
                raise InputError(f"cannot read {args.plotly}: {error.strerror}") from error
        page = render(args.kind, load(args.input), plotly)
        try:
            Path(args.output).write_text(page, encoding="utf-8")
        except OSError as error:
            raise InputError(f"cannot write {args.output}: {error.strerror}") from error
        if args.pdf:
            print_pdf(args.output, args.pdf, args.browser)
    except InputError as error:
        print(f"render.py: error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
