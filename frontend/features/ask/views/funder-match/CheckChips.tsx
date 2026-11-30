import { Check, CircleAlert, CircleHelp } from "lucide-react";
import type { MatchRow } from "@/lib/api";

type MatchCheck = MatchRow["card"]["checks"][number];

const LABEL: Record<MatchCheck["key"], string> = { "12a": "12A", "80g": "80G", audits: "Audits", csr1: "CSR-1", fcra: "FCRA" };
const STATE_NAME = { held: "held", short: "short", not_recorded: "not recorded", unreadable: "unreadable" } as const;

/* Which registrations Sangam holds for the organisation; a fact, not a verdict, so the score ignores it. */
export function CheckChips({ checks }: { checks: MatchCheck[] }) {
  return (
    <span className="check-chips">
      {checks.map((c) => {
        const Icon = c.state === "held" ? Check : c.state === "unreadable" ? CircleHelp : CircleAlert;
        const tone = c.state === "held" ? "held" : c.state === "unreadable" ? "unknown" : "missing";
        return (
          <span key={c.key} className="check-chip" data-tone={tone} title={`${LABEL[c.key]}: ${STATE_NAME[c.state]}`}>
            {LABEL[c.key]}
            <Icon className="icon icon-sm" aria-hidden />
          </span>
        );
      })}
    </span>
  );
}
