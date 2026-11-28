# Open Research Agent

**Find academic starting points without an LLM subscription.** A dependency-free, deterministic research-discovery pipeline: question → focused queries → Crossref metadata → deduplicated DOI reading list with query provenance. Unlike a full deep-research agent, v0.1 does not read full text or synthesize findings. It is a free discovery step before evidence review, not a substitute for it.

## Try it immediately (offline)

```sh
python research.py "agent evaluation" --angle limitations --fixture examples/synthetic.json
```

The fixture is invented for testing. Its DOI-shaped identifiers and paper titles are not real papers; do not cite them.

## Search live (network required)

```sh
python research.py "AI agent evaluation" --angle reliability --angle reproducibility --live --format json > reading-list.json
```

Python 3.10+; no install, account or key needed for the public Crossref API. See [Crossref documentation](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) and [access conditions](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication). Up to four queries, 20 results each, one-second pause between requests, 15-second request timeout, bounded responses. Rate limits and network failures still apply. Your query (and optional `--mailto` address) is sent to Crossref; never include confidential information. Do not automate bulk crawling with this CLI.

Results fuse ranks across user-supplied angles using reciprocal rank fusion (1/(60+rank)), not truth or quality scores. Duplicate DOI records collapse; conflicting metadata may require manual correction. Search errors are reported and cause exit code 2, even if other searches succeeded. Output is a reading list, not a fact-checked report. Read actual papers and evaluate their relevance and limitations. The original MIT-licensed code does not redistribute papers or abstracts.

## Verify

```sh
python -m unittest discover -s tests -v
```

Fixture tests cover planning, duplicate ranking, invalid metadata, query provenance, failure reporting, safe link encoding and CLI use. Live network integration is not verified by CI.
