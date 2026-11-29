---
title: 'wikipediaGATN: A Python package to derive the global air transportation networks'
tags:
  - Python
  - transportation
  - global air transportation networks
  - network science
  - epidemiology
authors:
  - name: Julien Arino
    orcid: 0000-0001-6409-5027
    equal-contrib: true
    affiliation: 1
  - name: Adriana-Stefania Ciupeanu
    orcid: 0000-0003-0833-2176
    equal-contrib: true
    affiliation: 1
affiliations:
  - name: University of Manitoba, Winnipeg, Manitoba, Canada
    index: 1
date: 28 November 2026
bibliography: paper.bib
---

# Summary

The global air transportation networks (GATN) for passengers and cargo underpin research across epidemiology, economics, geography, sociology, and transportation science. `wikipediaGATN` is an open-source Python package that extracts, validates, and assembles directed passenger and cargo air-route graphs from publicly available Wikipedia airport pages, enriched with public-domain airport metadata from OurAirports [@OurAirports]. It exports the networks in standard graph and sparse-matrix formats (GraphML, GEXF, DOT, CSV, and SciPy `.npz`), bundles pre-built global snapshots directly in its PyPI wheel for immediate offline analysis, and automates weekly refreshes with regression validation via GitHub Actions.

# Statement of need

Global air connectivity is central to modelling the international spread of infectious diseases [@ColizzaBarratBarthelemyVespignani:2006; @KhanArinoHuRaposoEtAl:2009], analysing geopolitical and economic communities [@GuimeraMossaTurtschiAmaral:2005], and teaching empirical network analysis. Commercial aviation providers (IATA, OAG, Cirium) maintain comprehensive schedule and traffic databases, but their cost and restrictive licences prevent redistribution and hinder reproducible research.

`wikipediaGATN` targets researchers in epidemiology, transportation, and network science—as well as instructors teaching graph theory and data science—who need an open, reproducible, and current representation of GATN *structure* rather than proprietary passenger volumes. By deriving route connectivity from Wikipedia's standardised airport articles and shipping both the pipeline and pre-built global graphs under open terms, the package lowers the barrier to reproducible air-network studies.

# State of the field

Researchers seeking air-transportation networks face distinct trade-offs across existing sources:

- **Commercial databases (IATA, OAG, Cirium)** provide authoritative schedules and traffic volumes, but licensing fees and non-redistribution clauses preclude open publication and classroom sharing.
- **OpenFlights** [@OpenFlights] long served as the default open route table, but its routes database has been largely unmaintained since 2014–2017 and no longer reflects current connectivity.
- **OpenSky Network** [@SchaferStrohmeierLendersEtAl:2014] and Python toolboxes built on it such as `traffic` [@Olive:2019] excel at crowdsourced ADS-B trajectory analysis, but sensor coverage is uneven outside Europe and North America, inferring scheduled route graphs from raw trajectories requires substantial aggregation, and passenger versus cargo schedules are not directly separated.
- **OurAirports** [@OurAirports] provides a public-domain registry of airport codes, coordinates, and regions, but does not record airline routes.

`wikipediaGATN` complements these resources by building on OurAirports for offline airport metadata while providing an open, redistributable, continuously refreshable scheduled-route graph. Its deliberate trade-off is omitting traffic volumes and depending on the completeness of individual Wikipedia airport articles.

# Software design

`wikipediaGATN` implements a modular, resumable pipeline designed around polite scraping, heterogeneous page markup, and explicit network semantics.

1. **Crawling and fill-up sweeps.** From a user-chosen seed airport (e.g., Winnipeg, `YWG`), a rate-limited breadth-first crawl follows Wikipedia "Airlines and destinations" links until no new reachable airports are found (~4,250 airports in 7–9 hops). A subsequent fill-up sweep checks active OurAirports [@OurAirports] entries with Wikipedia articles, adding ~150 airports outside the main passenger component.
2. **Parsing and fallback provenance.** Infoboxes and passenger/cargo route tables are parsed from wikitext and HTML (`mwparserfromhell`, BeautifulSoup), capturing seasonal and not-yet-started route annotations. For pages lacking parseable tables, the package falls back to spaCy named-entity extraction [@HonnibalMontaniVanLandeghemBoyd:2020]. Because that fallback can misclassify non-airline entities, provenance is tracked end-to-end: fallback airports suppress published airline counts (assigning edge weight `1` and omitting `nb_airlines`) and are flagged `airlines_reliable = False` on the passenger graph.
3. **Offline-first resolution and cross-platform storage.** Unmapped destination links are resolved against a locally cached OurAirports table before falling back to Wikipedia scraping. Per-airport JSON files escape Windows-reserved device names (`AUX`, `NUL`, `PRN`, etc.) on disk so cloning and crawling work cleanly across operating systems.
4. **Graph semantics and export.** Directed graphs are built with NetworkX [@HagbergSchultSwart:2008] and exported alongside SciPy sparse adjacency matrices [@VirtanenGommersOliphantEtAl:2020] and interactive Plotly visualisations. Key semantics are encoded directly in the exports:
   - **Nodes** use 3-letter IATA codes where available and 4-letter ICAO codes otherwise (~90 passenger nodes), tagged with `code_type` (`"IATA"` or `"ICAO"`).
   - **Edge weights** give the number of distinct airlines on a directed route (1–25 passenger; 1–19 cargo), *not* binary presence flags.
   - **Seasonality** is encoded via a `seasonal` edge attribute (`1` = seasonal-only or not-yet-started; `0` = year-round).
   - **Symmetric exports** (suffixed `_sym`) apply the element-wise maximum $\max(A, A^{\mathsf{T}})$ rather than the sum, providing an undirected view that tolerates asymmetric Wikipedia under-reporting without overwriting directed files.
   - **Partial cargo coverage** is documented explicitly because the crawler follows passenger destination links (~920 airports and ~4,650 directed routes, ~46% bidirectional, versus ~4,360 airports and ~64,100 directed routes, ~89% bidirectional, in the current passenger snapshot; exact counts are updated weekly in `data/public/run_summary.md`).

To support immediate offline use without a multi-hour crawl, the PyPI wheel bundles the pre-built passenger and cargo graphs, sparse matrices, node lists, and `airports_information.csv`, while excluding the large Plotly HTML files and raw JSONs. A weekly GitHub Actions workflow incrementally refreshes modified Wikipedia pages, rebuilds the networks, validates the rebuild against the committed baseline (`scripts/validate_refresh.py`, checking node/edge drops, top-25 hub out-degrees, and zero-out-degree spikes), and opens a CI-tested pull request rather than pushing directly to `main`. Source code is licensed under GPL-3.0-or-later, while published data products document their upstream terms (Wikipedia CC BY-SA 4.0 and OurAirports public domain).

# Research impact statement

An earlier version of this pipeline was used during the early stages of the COVID-19 pandemic to produce daily assessments of the next ISO-3166-1 jurisdictions likely to report imported cases, contributing to a technical report commissioned by the Public Health Agency of Canada [@ArinoPortetBajeuxCiupeanu:2020] and ongoing epidemiological modelling studies. The networks are also used regularly in teaching—including the *Mathematics of Data Science* course at the University of Manitoba—to demonstrate real-world graph analysis, centrality, and community structure. Distributing pre-built snapshots on PyPI alongside offline fixture-based tests, Sphinx documentation, and validated weekly refreshes makes the dataset directly reusable across research and instruction.

# AI usage disclosure

Generative AI tools (Claude and Gemini) were used to assist with software refactoring, writing tests, drafting documentation, and editing this manuscript. All architectural decisions, network-semantics definitions, validation criteria, and final code and manuscript text were reviewed, verified, and approved by the authors.

# Acknowledgements

We acknowledge useful discussions with Stéphanie Portet (University of Manitoba). JA acknowledges years of fruitful collaboration with Kamran Khan, CEO of BlueDot.global, through whom he had access to extensive commercial aviation data, as well as support from the Public Health Agency of Canada during the early stages of the COVID-19 pandemic.

# References