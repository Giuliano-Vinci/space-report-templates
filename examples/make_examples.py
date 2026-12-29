# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy"]
# ///
"""Write examples/report.json and examples/results.json: a model of the Io plasma torus fitted to synthetic electron densities.

The densities are drawn from a sum of four Gaussian components with random scatter; no measurement is used.
"""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
COMPONENTS = {"Cold torus": "#4C78A8", "Ribbon": "#F2A541", "Warm torus": "#D1495B", "Extended torus": "#7A6C9D"}
# Density at the centre (cm^-3), distance, width and scale height (Jupiter radii): only the source of the synthetic data.
TRUTH = np.array([[1450, 5.22, 0.17, 0.14], [1900, 5.63, 0.09, 0.55], [2050, 5.95, 0.36, 0.95], [620, 6.9, 1.35, 1.25]])
HEIGHTS = (0.02, 0.08, -0.15, 0.35, -0.7, 1.1)  # of the six scans, at 7 Jupiter radii
SCATTER = 0.10
INFERNO = [[0, "#000004"], [0.13, "#1B0C41"], [0.25, "#4A0C6B"], [0.38, "#781C6D"], [0.5, "#A52C60"], [0.63, "#CF4446"],
           [0.75, "#ED6925"], [0.88, "#FB9B06"], [1, "#FCFFA4"]]
rng = np.random.default_rng(1979)


def parts(p, r, z):
    """The density of each component at distance r from Jupiter and height z over the centrifugal equator."""
    n, centre, width, height = np.reshape(p, (-1, 4)).T[..., None]
    return n * np.exp(-((np.ravel(r) - centre) / width) ** 2 - (np.ravel(z) / height) ** 2)


def total(p, r, z):
    return parts(p, r, z).sum(axis=0)


def measure():
    scans = []
    for height in HEIGHTS:
        r = np.sort(rng.uniform(5, 9, 170))
        z = height + 0.05 * (r - 7)
        longitude = rng.uniform(0, 360, r.size)
        wave = 1 + 0.12 * np.cos(np.radians(longitude - 200))
        scans.append((r, z, longitude, total(TRUTH, r, z) * wave * np.exp(rng.normal(0, SCATTER, r.size))))
    return scans


def fit(scans):
    r, z, _, density = (np.concatenate(c) for c in zip(*scans))
    start = (TRUTH * rng.uniform(0.9, 1.1, TRUTH.shape))
    start[:, 1] = TRUTH[:, 1] + 0.05
    result = least_squares(lambda p: np.log(total(p, r, z) + 1) - np.log(density + 1), start.ravel(), x_scale=start.ravel(),
                           bounds=(start.ravel() * 0.3, start.ravel() * 3))
    if not result.success:
        raise RuntimeError(f"the fit of the synthetic densities failed: {result.message}")
    error = np.sqrt(np.diag(np.linalg.inv(result.jac.T @ result.jac)) * 2 * result.cost / (r.size - 16))
    return result.x.reshape(4, 4), error.reshape(4, 4)


def axis(title, **more):
    return {"title": {"text": title}, "gridcolor": "#EBF0F8", "zerolinecolor": "#EBF0F8", "automargin": True, **more}


def rounded(values, digits=1):
    return np.round(values, digits).tolist()


def value(v, e, digits):
    return f"{v:.{digits}f} ± {e:.{digits}f}"


def report(scans, p, e):
    grid = np.linspace(5, 9, 401)
    colours = ["#9ECAE1", "#3182BD"]
    radial = [{"type": "scattergl", "mode": "markers", "name": f"scan {i + 1}", "x": rounded(s[0], 3), "y": rounded(s[3]),
               "marker": {"size": 5, "color": colours[i], "opacity": 0.7}} for i, s in enumerate(scans[:2])]
    for (name, colour), density in zip(COMPONENTS.items(), parts(p, grid, 0 * grid)):
        radial.append({"type": "scatter", "mode": "lines", "name": name, "x": rounded(grid, 3), "y": rounded(density), "line": {"color": colour, "dash": "dot"}})
    radial.append({"type": "scatter", "mode": "lines", "name": "model", "x": rounded(grid, 3), "y": rounded(total(p, grid, 0 * grid)),
                   "line": {"color": "#1C2330", "width": 3}})
    r, z = np.linspace(5, 9, 121), np.linspace(-2, 2, 81)
    field = total(p, *np.meshgrid(r, z)).reshape(z.size, r.size)
    meridian = [{"type": "heatmap", "x": rounded(r, 3), "y": rounded(z, 3), "z": rounded(field, 0), "colorscale": INFERNO, "zsmooth": "best",
                 "colorbar": {"title": {"text": "cm<sup>-3</sup>"}}, "hovertemplate": "%{x} R<sub>J</sub>, %{y} R<sub>J</sub><br>%{z} cm<sup>-3</sup><extra></extra>"}]
    z = np.linspace(-2, 2, 401)
    vertical = [{"type": "scatter", "mode": "lines", "name": f"{at} R<sub>J</sub>", "x": rounded(z, 3), "y": rounded(total(p, at + 0 * z, z)),
                 "line": {"color": colour, "width": 2.5}} for at, colour in zip((5.2, 5.6, 6.0, 7.5), COMPONENTS.values())]
    peak = grid[np.argmax(total(p, grid, 0 * grid))]
    rj = "distance from Jupiter (R<sub>J</sub>)"

    def figure(data, title, height, x, y, **more):
        return {"type": "figure", "figure": {"data": data, "layout": {"title": {"text": title}, "height": height, "xaxis": x, "yaxis": y, **more}}}

    return {
        "lang": "en", "title": "Io plasma torus: electron density model", "subtitle": "Synthetic densities, for illustration only",
        "badge": {"text": "example", "kind": "ok"},
        "sections": [
            {"title": "Overview", "blocks": [
                {"type": "tiles", "items": [
                    {"label": "Highest density", "value": f"{total(p, [peak], [0])[0]:.0f} cm^{{−3}}", "note": "on the centrifugal equator"},
                    {"label": "Where", "value": f"{peak:.2f} R_{{J}}", "note": "from the centre of Jupiter"},
                    {"label": "Samples", "value": str(sum(s[0].size for s in scans)), "note": f"{len(scans)} scans, 5 to 9 R_{{J}}"},
                    {"label": "Model", "value": "4 components", "note": "Gaussian in distance and height"}]},
                figure(radial, "Density along the centrifugal equator", 460, axis(rj), axis("electron density (cm<sup>-3</sup>)"))]},
            {"title": "Structure", "blocks": [
                figure(meridian, "Model in the meridian plane", 460, axis(rj), axis("height over the equator (R<sub>J</sub>)")),
                figure(vertical, "Density against height, at four distances", 420, axis("height over the equator (R<sub>J</sub>)"),
                       axis("electron density (cm<sup>-3</sup>)"))]},
            {"title": "Components", "blocks": [
                {"type": "table", "title": None, "collapsed": None,
                 "columns": [{"label": c, "align": a} for c, a in (("component", "left"), ("density (cm^{−3})", "right"), ("distance (R_{J})", "right"),
                                                                     ("width (R_{J})", "right"), ("scale height (R_{J})", "right"))],
                 "rows": [{"cells": [name, value(v[0], s[0], 0), *(value(v[k], s[k], 3) for k in (1, 2, 3))]} for name, v, s in zip(COMPONENTS, p, e)]},
                {"type": "list", "title": "Notes", "items": [
                    "The density is the sum of four components, each n exp[−(r − r_{0})^{2}/w^{2} − z^{2}/h^{2}].",
                    "The densities are synthetic: these numbers say nothing about the real torus."]}]},
            {"title": "Scans", "blocks": [
                {"type": "table", "title": "The six scans", "collapsed": False,
                 "columns": [{"label": c, "align": a} for c, a in (("scan", "left"), ("samples", "right"), ("lowest height (R_{J})", "right"),
                                                                     ("highest height (R_{J})", "right"), ("highest density (cm^{−3})", "right"))],
                 "rows": [{"cells": [f"scan {i + 1}", s[0].size, f"{s[1].min():.2f}".replace("-", "−"), f"{s[1].max():.2f}".replace("-", "−"), f"{s[3].max():.0f}"]}
                          for i, s in enumerate(scans)]}]}],
    }


def results(scans, p, e):
    r, z, longitude, density = (np.concatenate(c) for c in zip(*scans))
    ratio = density / total(p, r, z)
    sectors = []
    for first in range(0, 360, 45):
        low, middle, high = np.percentile(ratio[(longitude >= first) & (longitude < first + 45)], (16, 50, 84))
        sectors.append({"label": f"{first}°–{first + 45}°", "points": [{"value": round(float(middle), 3), "error": round(float(high - low) / 2, 3)}]})
    panels = []
    for i, (rs, zs, _, ns) in enumerate(scans):
        panels.append({"name": f"Scan {i + 1}", "note": f"height {zs.mean():.2f} R".replace("-", "−") + "_{J}", "points": {"x": rounded(rs, 3), "y": rounded(ns)},
                       "curve": {"x": rounded(rs, 3), "y": rounded(total(p, rs, zs))}})
    return {
        "lang": "en", "title": "Electron density of the Io plasma torus", "subtitle": "Synthetic densities, for illustration only.",
        "sections": [
            {"title": "A model with four components", "new_page": False, "blocks": [
                {"type": "text", "small": False, "text": f"Four Gaussian components describe {r.size} densities between 5 and 9 Jupiter radii. "
                                                          "The ribbon is the narrowest, the cold torus the flattest."},
                {"type": "table", "title": None, "columns": [{"label": c, "align": "right" if k else "left", "strong": k == 1} for k, c in enumerate(
                    ("Component", "Density (cm^{−3})", "Distance (R_{J})", "Width (R_{J})", "Scale height (R_{J})"))],
                 "rows": [{"cells": [name, value(v[0], s[0], 0), *(value(v[k], s[k], 3) for k in (1, 2, 3))]} for name, v, s in zip(COMPONENTS, p, e)]},
                {"type": "text", "small": True, "text": "Density at the centre of each component. Distance from the centre of Jupiter; height from the centrifugal equator."}]},
            {"title": "The torus changes with longitude", "new_page": False, "blocks": [
                {"type": "chart", "legend": ["synthetic densities"], "axis": {"min": 0.7, "max": 1.3, "tick": 0.1, "label": "density over the model, by longitude; the bars hold two thirds of the samples"},
                 "band": [0.95, 1.05], "line": 1, "rows": sectors},
                {"type": "list", "title": "How to read these results", "items": [
                    {"lead": "The torus is denser near 200° of longitude", "text": "than on the opposite side, because the synthetic data were made so."},
                    {"lead": "The cold torus is seen only close to the equator:", "text": "only scans 1 and 2 cross it."}]}]},
            {"title": "Density along the six scans", "new_page": True, "blocks": [
                {"type": "text", "small": False, "text": "Points: synthetic densities in cm^{−3}. Line: the model."},
                {"type": "panels", "title": None, "x_label": "distance from Jupiter (Jupiter radii)", "y": {"min": 0, "max": 4000, "tick": 1000},
                 "off_scale_label": "off scale", "items": panels},
                {"type": "text", "small": True, "text": "Every scan crosses the torus at an almost constant height."}]}],
    }


if __name__ == "__main__":
    data = measure()
    model, spread = fit(data)
    for name, content in (("report", report(data, model, spread)), ("results", results(data, model, spread))):
        (HERE / f"{name}.json").write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
