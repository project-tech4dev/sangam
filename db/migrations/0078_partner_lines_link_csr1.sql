-- Partner lines saved before their NGO was in Sangam, linked once: by the CSR-1 they carry, then by exact name or
-- alias. Only a value exactly one org holds links; promote.link_partner_lines does the same for orgs added later.

UPDATE funder_activity fa SET partner_org_id = u.org_id
  FROM (SELECT upper(btrim(id_value)) AS csr1, min(org_id) AS org_id FROM org_identifiers
         WHERE id_type = 'csr1' AND btrim(id_value) <> ''
         GROUP BY 1 HAVING count(DISTINCT org_id) = 1) u
 WHERE fa.kind = 'partner' AND fa.partner_org_id IS NULL
   AND (fa.recipient_country IS NULL OR fa.recipient_country = 'IN')
   AND upper(btrim(fa.partner_csr1)) = u.csr1;

UPDATE funder_activity fa SET partner_org_id = u.org_id
  FROM (SELECT lower(btrim(n)) AS name, min(o.id) AS org_id
          FROM orgs o, unnest(array_prepend(o.name, coalesce(o.aliases, '{}'))) AS n
         WHERE btrim(n) <> ''
         GROUP BY 1 HAVING count(DISTINCT o.id) = 1) u
 WHERE fa.kind = 'partner' AND fa.partner_org_id IS NULL
   AND (fa.recipient_country IS NULL OR fa.recipient_country = 'IN')
   AND lower(btrim(fa.partner_name)) = u.name;
