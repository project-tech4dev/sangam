# Boundary files

Boundaries of India's states and districts, keyed by LGD code (Local Government Directory), for the funder spend map.

- `states.geojson`: 36 states and union territories. Properties: `lgd`, `name`.
- `districts.geojson`: 786 districts. Properties: `lgd`, `name`, `st` (the state's LGD code).

Two districts in Pakistan-administered Kashmir (Muzaffarabad, Mirpur) have `lgd` 0 because LGD gives them no code; they stay so the outline has no hole, and a join must skip 0.

Six districts on the LGD list have no boundary yet at the source (Sham, Changthang, Nubra, Zanskar, Drass, Sankoo); their area sits inside the districts they came from.

## Source and licence

- Source: Bharat Atlas, https://bharatlas.com (layers `lgd_states` and `lgd_districts`).
- States: release of December 2023, boundaries from NIC Bharatmaps mapped to LGD codes (compiled by ramSeraph). Licence CC0 1.0.
- Districts: release 2026.12, fetched 2026-12-06, from the NIC Bharatmaps district map. Licence CC BY 4.0.
- Credit: Local Government Directory (LGD) and NIC Bharatmaps, via Bharat Atlas (bharatlas.com).
- LGD asks that its material is reproduced accurately and not in a misleading context.
- The outline is the Indian government's own (NIC Bharatmaps): all of Jammu and Kashmir and Ladakh are inside it.

## Rebuild

Download the two GeoJSON files into a scratch directory, then run mapshaper from outside it:

```
curl -LO https://data.bharatlas.com/admin/states/LGD_States.geojson
curl -LO https://data.bharatlas.com/admin/districts/LGD_Districts.b80d1427.geojson

npx mapshaper@0.8.23 LGD_States.geojson -simplify 5% keep-shapes \
  -rename-fields lgd=State_LGD,name=Remarks -filter-fields lgd,name \
  -o frontend/public/geo/states.geojson format=geojson precision=0.0001

npx mapshaper@0.8.23 LGD_Districts.b80d1427.geojson -filter '!this.isNull' -simplify 5% keep-shapes \
  -rename-fields lgd=dist_lgd,name=dtname,st=state_lgd -filter-fields lgd,name,st \
  -o frontend/public/geo/districts.geojson format=geojson precision=0.0001
```

Simplifying to 5%, not 8%, keeps the district file under 1.5 MB gzipped. mapshaper 0.6.102 and 0.8.23 both rebuild the
committed files byte for byte from the 2026-12-06 downloads; pin the version so a later rebuild differs only
when the source does.

Then check the new files' LGD codes against `locations`. This prints the SQL with the files' codes in it,
and `make psql` runs it (read-only; `ENV=staging` for production's codes):

```
python3 - <<'EOF' > /tmp/lgd_check.sql
import json
for kind, f in (("state", "states"), ("district", "districts")):
    codes = sorted({str(x["properties"]["lgd"]) for x in json.load(open(f"frontend/public/geo/{f}.geojson"))["features"]} - {"0"})
    vals = ",".join(f"('{c}')" for c in codes)
    print(f"with g(lgd) as (values {vals}) select '{kind}' kind, coalesce(l.lgd_code, g.lgd) lgd, l.name, "
          f"case when g.lgd is null then 'no boundary' else 'not in locations' end problem "
          f"from (select lgd_code, name from locations where kind = '{kind}' and lgd_code is not null) l "
          f"full join g on g.lgd = l.lgd_code where g.lgd is null or l.lgd_code is null order by 2;")
EOF
make psql ENV=staging < /tmp/lgd_check.sql
```

A place with `no boundary` is counted under its state on the map (a district) or not drawn (a state); expect
the six districts above. A code `not in locations` draws an outline no spend can shade. Update the counts at
the top of this file to match.
