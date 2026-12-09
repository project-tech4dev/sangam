from datetime import datetime

from app.schemas.common import ReadModel


class ActivityLineOut(ReadModel):
    id: int                         # funder_activity.id, cited as [activity:N]
    funder_id: int
    funder_slug: str
    funder_name: str
    kind: str                       # spend, footprint, partner or programme
    fiscal_year: str
    amount: float | None = None     # INR; null means not public, never zero
    partner_name: str | None = None
    project_name: str | None = None
    partner_org_slug: str | None = None   # set only when the partner is an organisation Sangam holds
    program_name: str | None = None
    place_name: str | None = None
    source_name: str | None = None
    source_url: str | None = None
    fetched_at: datetime | None = None
