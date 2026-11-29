# Interactive Visualisations

The interactive Plotly visualisations for the latest published passenger and cargo networks are built automatically in CI and hosted on GitHub Pages (rather than committed to git on every weekly refresh).

Click any airport node in a visualisation to highlight its direct connections; double-click to reset.

## Passenger network (`pax`)

- [Geographic map (2D)](https://julien-arino.github.io/wikipediaGATN/visualisations/global-air-pax-network-plotly-geographic.html)
- [Orthographic globe (3D)](https://julien-arino.github.io/wikipediaGATN/visualisations/global-air-pax-network-plotly-globe.html)
- [Network topology layout](https://julien-arino.github.io/wikipediaGATN/visualisations/global-air-pax-network-plotly-graph.html)

## Cargo network (`cargo`)

- [Geographic map (2D)](https://julien-arino.github.io/wikipediaGATN/visualisations/global-air-cargo-network-plotly-geographic.html)
- [Orthographic globe (3D)](https://julien-arino.github.io/wikipediaGATN/visualisations/global-air-cargo-network-plotly-globe.html)
- [Network topology layout](https://julien-arino.github.io/wikipediaGATN/visualisations/global-air-cargo-network-plotly-graph.html)

## Building locally

To generate the HTML files locally into `data/public/` from your current network exports:

```bash
python -m wikipediaGATN.visualise_gatn
```
