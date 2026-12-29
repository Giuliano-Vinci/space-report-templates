import copy
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import render  # noqa: E402

DATA = {kind: render.load(ROOT / "examples" / f"{kind}.json") for kind in render.KINDS}


@pytest.fixture
def data():
    return copy.deepcopy(DATA)


def block(document, kind):
    return next(b for s in document["sections"] for b in s["blocks"] if b["type"] == kind)


@pytest.mark.parametrize("kind", render.KINDS)
def test_examples_render_without_leftovers(kind, data):
    page = render.render(kind, data[kind])
    assert page.startswith("<!doctype html>")
    assert not re.search(r"\{%|%\}|\{\{ ", page)
    assert "SPDX" not in page  # the licence note of the template stays out of the reports


@pytest.mark.parametrize("kind", render.KINDS)
def test_text_is_escaped_and_scripts_are_marked_up(kind, data):
    data[kind]["sections"][0]["title"] = "<b>x</b> n_{e} & 10^{-6} snake_case"
    page = render.render(kind, data[kind])
    assert "<h2>&lt;b&gt;x&lt;/b&gt; n<sub>e</sub> &amp; 10<sup>-6</sup> snake_case</h2>" in page


def test_figures_cannot_close_their_script(data):
    block(data["report"], "figure")["figure"]["layout"]["title"]["text"] = "</script><b>"
    assert "</script><b>" not in render.render("report", data["report"])


def test_cells_can_be_shaded(data):
    table = block(data["report"], "table")
    table["rows"][0]["cells"][1] = {"text": "7", "shade": "hi"}
    before = copy.deepcopy(data)
    assert '<td class="n hi">7</td>' in render.render("report", data["report"])
    assert data == before  # rendering does not change its input


def test_plotly_is_embedded(data):
    page = render.render("report", data["report"], plotly="/* banner */ '</script>'")
    assert "/* banner */" in page and "cdn.jsdelivr.net" not in page and "'<\\/script>'" in page
    with pytest.raises(render.InputError, match="only for the report"):
        render.render("results", data["results"], plotly="x")


@pytest.mark.parametrize("kind, change, message", [
    ("report", lambda d: d.pop("subtitle"), "'subtitle' is a required property"),
    ("report", lambda d: d.update(typo=1), "'typo' was unexpected"),
    ("report", lambda d: d["sections"][0]["blocks"][0].update(type="tile"), r"sections\[0\]\.blocks\[0\]\.type"),
    ("report", lambda d: block(d, "table")["columns"].pop(), r"rows\[0\]: found 5 cells, expected 4, as many as columns"),
    ("results", lambda d: block(d, "table")["rows"][1]["cells"].pop(), r"rows\[1\]: found 4 cells, expected 5"),
    ("results", lambda d: block(d, "chart")["legend"].append("b"), r"rows\[0\]: found 1 points, expected 2"),
    ("results", lambda d: block(d, "panels")["items"][1]["points"]["y"].pop(), r"items\[1\]\.points\.y: found 169 values, expected 170"),
    ("results", lambda d: block(d, "panels")["y"].update(tick=0), r"\.y\.tick"),
])
def test_wrong_input_is_named(kind, change, message, data):
    change(data[kind])
    with pytest.raises(render.InputError, match=message):
        render.render(kind, data[kind])


def test_command_line(tmp_path, capsys):
    out = tmp_path / "out.html"
    assert render.main(["report", str(ROOT / "examples/report.json"), "-o", str(out)]) == 0 and out.exists()
    for text, message in (('{"x": NaN}', "NaN is not a valid JSON number"), ('{"x": ', "not valid JSON"), ("{}", "required property")):
        bad = tmp_path / "bad.json"
        bad.write_text(text)
        assert render.main(["report", str(bad), "-o", str(tmp_path / "no.html")]) == 2
        error = capsys.readouterr().err
        assert error.startswith("render.py: error: ") and message in error and error.count("\n") == 1
    assert not (tmp_path / "no.html").exists()
    assert render.main(["report", "missing.json", "-o", str(out)]) == 2
    assert render.main(["report", str(bad), "-o", str(out), "--pdf", "x.pdf"]) == 2
