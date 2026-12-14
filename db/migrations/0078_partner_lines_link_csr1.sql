-- Partner lines saved before their NGO was in Sangam, linked once: by the CSR-1 they carry, then by exact name or
-- alias. Only a value exactly one org holds links; promote.link_partner_lines does the same for orgs added later.

DROP TABLE IF EXISTS pg_temp.linked_0078;
CREATE TEMP TABLE linked_0078 (id bigint PRIMARY KEY, org_id bigint NOT NULL) ON COMMIT DROP;

WITH u AS (
  SELECT upper(regexp_replace(id_value, '[^A-Za-z0-9]', '', 'g')) AS csr1, min(org_id) AS org_id FROM org_identifiers
   WHERE id_type = 'csr1' AND upper(regexp_replace(id_value, '[^A-Za-z0-9]', '', 'g')) <> ''
   GROUP BY 1 HAVING count(DISTINCT org_id) = 1
), done AS (
  UPDATE funder_activity fa SET partner_org_id = u.org_id FROM u
   WHERE fa.kind = 'partner' AND fa.partner_org_id IS NULL
     AND (fa.recipient_country IS NULL OR fa.recipient_country = 'IN')
     AND upper(regexp_replace(fa.partner_csr1, '[^A-Za-z0-9]', '', 'g')) = u.csr1
  RETURNING fa.id, fa.partner_org_id
)
INSERT INTO linked_0078 SELECT * FROM done;

-- A line whose CSR-1 differs from the org's is another organisation of that name.
WITH u AS (
  SELECT lower(btrim(n)) AS name, min(o.id) AS org_id
    FROM orgs o, unnest(array_prepend(o.name, coalesce(o.aliases, '{}'))) AS n
   WHERE btrim(n) <> ''
   GROUP BY 1 HAVING count(DISTINCT o.id) = 1
), done AS (
  UPDATE funder_activity fa SET partner_org_id = u.org_id FROM u
   WHERE fa.kind = 'partner' AND fa.partner_org_id IS NULL
     AND (fa.recipient_country IS NULL OR fa.recipient_country = 'IN')
     AND lower(btrim(fa.partner_name)) = u.name
     AND NOT (coalesce(upper(regexp_replace(fa.partner_csr1, '[^A-Za-z0-9]', '', 'g')), '') <> '' AND EXISTS (
       SELECT 1 FROM org_identifiers i WHERE i.org_id = u.org_id AND i.id_type = 'csr1' AND upper(regexp_replace(i.id_value, '[^A-Za-z0-9]', '', 'g')) <> ''))
  RETURNING fa.id, fa.partner_org_id
)
INSERT INTO linked_0078 SELECT * FROM done;

-- Undo compares each row with its logged new_row, so the log carries the link too, as 0070 and 0073 do.
UPDATE catalog_writes w
   SET new_row = jsonb_set(w.new_row, '{partner_org_id}', to_jsonb(l.org_id)),
       old_row = CASE WHEN w.old_row IS NULL THEN NULL
                      ELSE jsonb_set(w.old_row, '{partner_org_id}', to_jsonb(l.org_id)) END
  FROM linked_0078 l
 WHERE w.table_name = 'funder_activity' AND (w.new_row->>'id')::bigint = l.id;
