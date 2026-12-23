/* What a use-case view says to someone signed in who belongs to no organisation. */
export function NoOrgCard({ view, shows }: { view: string; shows: string }) {
  return (
    <div className="card view-measure">
      <div className="card-title">{view} works for an organisation</div>
      <div className="card-body">
        You are signed in but not a member of an organisation yet. Ask your organisation&apos;s admin to add you, or ask
        Sangam staff. Once you belong to one, {shows} appear here.
      </div>
    </div>
  );
}
