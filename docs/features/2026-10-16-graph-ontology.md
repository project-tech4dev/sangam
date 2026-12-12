# The knowledge graph holds Sangam's types and taxonomy only

**Status:** built on `graph-ontology`, not merged. Nothing here writes Postgres: it reads the catalog
and writes Neo4j.

## What it does

Graphiti's default extraction makes every named thing a generic `Entity` and invents relationship names
per document. Now every `add_episode` call (`repositories/graph_search.py::extract`) passes one ontology
(`integrations/graph_ontology.py`):

- **Six entity types**: Organization, Funder, Location, Program, Theme, Person, with
  `excluded_entity_types=["Entity"]`, so anything that fits none of them is not written.
- **Eight relationships**: FUNDS, WORKS_IN, RUNS, FOCUSES_ON, LOCATED_IN, PART_OF, PARTNERS_WITH and
  LEADS, each allowed only between the type pairs in `EDGE_TYPE_MAP`. Graphiti keeps an edge outside the
  map under its free-text name, so `extract` deletes those afterwards and reports them as `dropped_facts`.
- **A closed theme list.** The extraction instructions list every active domain, theme and sub-theme
  label from `tags`, and ask for the most specific one that fits.

## The catalog comes first

`make graph-seed` (`seed/graph_seed.py`) and `POST /api/graph/catalog` call
`graph_catalog.sync_catalog`. It writes orgs, funders, the places they use, programmes and the whole
domain → theme → sub-theme tree as typed nodes with fixed uuids (`uuid5(group/sangam_id)`), plus the
edges Postgres already knows. No model is called; only embeddings are made. A re-run updates in place
and deletes catalog nodes whose row is gone.

Because those nodes have embeddings, Graphiti's own deduplication usually resolves a mention in a
document onto them.

## After each chunk

1. `link_nodes` gives each typed entity the `sangam_id` of the catalog row it names (exact name or alias
   first, then a trigram match of 0.6 or above). Themes match only the taxonomy kinds.
2. `reconcile_themes` folds a Theme that matched a taxonomy row but became a separate node into that
   row's catalog node: its edges and mentions move over, then the duplicate is deleted. A Theme that
   matches no taxonomy row gets the label `Unmapped` and is listed as `unmapped`. Nothing is deleted for
   being unmapped.

Only Themes are merged. Organisations and funders keep a `sangam_id` link, but a fuzzy name match is
not certain enough to merge two of them.

## Search

`search_graph` (the Ask tool) and `POST /api/graph/search` take `types`, which becomes Graphiti's
`SearchFilters(node_labels=...)`. Each fact comes back with its two ends' type and, for catalog orgs
and funders, their `[org:N]` / `[funder:N]` marker.

## Rebuilding an existing graph

Nodes extracted before this have no type. To rebuild, clear the group (`DELETE /api/graph?group_id=`),
run `make graph-seed`, then add the documents again. This writes Neo4j and costs embedding and
extraction calls, so it is run by hand.
