# space-report-templates

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25754645.svg)](https://doi.org/10.5281/zenodo.25754645)

Two report templates for space science and engineering, and a small renderer that fills them from JSON.

| Template | What it is |
|---|---|
| `templates/report.html` | Interactive report for the screen: figures to zoom and hover, tables, key numbers |
| `templates/results.html` | A4 summary to print: tables, small plots, short text |

![Interactive report](docs/report.png)

![Printable summary, first page](docs/results%201.png)

![Printable summary, second page](docs/results%202.png)

The examples fit a model of the Io plasma torus to electron densities. The densities are synthetic: they show the layout, not the real torus.

## Use

Python 3.10 or later. With [uv](https://docs.astral.sh/uv/) there is nothing to install:

```
uv run render.py report  examples/report.json  -o report.html
uv run render.py results examples/results.json -o results.html --pdf results.pdf
```

Otherwise `pip install -r requirements.txt` and use `python render.py`.

- `--pdf` prints the summary with Chrome, Chromium or Edge; give the path with `--browser` if none is found.
- The report loads Plotly from a CDN. For a report that works offline, download `plotly.min.js` 4.1.1 and add
  `--plotly plotly.min.js`: it is embedded, with its licence notice.
- The summary loads the Inter typeface from a CDN; offline it uses an installed Inter, or the system font.

Open a template directly in a browser to see its empty layout.

## Input

A document is a list of sections, and a section is a list of blocks:

| Block | Report | Summary |
|---|---|---|
| `tiles`: key numbers | yes | |
| `facts`: names and values | yes | |
| `figure`: any Plotly figure | yes | |
| `table`, `list` | yes | yes |
| `text` | | yes |
| `chart`: points with horizontal bars | | yes |
| `panels`: small plots, points and a curve | | yes |

`schema/report.schema.json` and `schema/results.schema.json` describe the two inputs, and `examples/` has one of each.
The input is checked first, and an error names the field at fault.

- Format the numbers of tables as text, with the digits you want to show. Only plotted values are numbers.
- `_{...}` makes a subscript and `^{...}` a superscript: `R_{J}`, `cm^{−3}`. Inside a figure use Plotly's `<sub>` and `<sup>`.
- From Python, a figure is `json.loads(figure.to_json())`.
- Every visible word comes from the input, so a document can be in any language.

`uv run examples/make_examples.py` writes both examples; its code shows how to build the inputs.

## Test

```
pip install pytest
pytest
```

## Cite

See `CITATION.cff`, or "Cite this repository" on GitHub.

## Licence

MIT (`LICENSE`), except the two files in `templates/`, which are under MIT No Attribution (MIT-0), as their headers say.
Their HTML and CSS end up in every document you render: with MIT-0 you can share those documents without any notice.

Plotly.js (MIT) and Inter (SIL Open Font License 1.1) are not part of this repository.
