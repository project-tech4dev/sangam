# Link partner lines by CSR-1 (#556) — short design

**Why.** A funder's partner line links to a Sangam org only by name, at write time or when the org is promoted.
7,178 unlinked Indian partner lines carry the partner's CSR-1, a registration that identifies the NGO whatever the
spelling, and none of it is used. Funder Match's relationship criterion reads only `partner_org_id`.

**Approaches.**
1. *Picked:* CSR-1 joins the name in both places a line is linked, plus a one-off backfill.
2. Link partners that are themselves funders (`partner_funder_id`, 339 lines): Funder Match does not read it.
3. Research the 13k unlinked partner NGOs: a pool/import decision, not this issue.

**Design.**
- `promote_facts._partner_org(conn, name, csr1)`: passes `{"csr1": csr1}` to `resolve_org`, whose identifier step
  runs before the name steps, so a line is linked at write time by its CSR-1.
- `promote.link_partner_lines`: also links unlinked lines whose `partner_csr1` equals one of the org's `csr1`
  identifiers (trimmed, case-insensitive), beside the existing name match.
- Migration `0078`: links existing unlinked partner lines once, by CSR-1, then by exact name or alias, each only
  where exactly one org matches. Today that is about 5 lines; it matters as orgs arrive.

**Not doing.** `partner_funder_id`; trigram or other fuzzy matches (they only propose).

**Tests.** Write time: a line whose name differs but whose CSR-1 is an org's links to it. Promote: an org with a
CSR-1 links an earlier line of another spelling, and not a line with a different CSR-1. Migration: on invented rows,
a CSR-1 shared by two orgs links neither; rerunning changes nothing.
