import { describe, expect, it } from "vitest";
import { scoreEntry } from "@/features/ask/lib/indexRows";

describe("scoreEntry", () => {
  it("names a side it lacks in words, and keeps the link", () => {
    const row = { id: 7, org_id: 9, funder_id: 4, org_name: null, funder_name: null } as Parameters<typeof scoreEntry>[0];
    expect(scoreEntry(row, "f-slug")).toEqual({ id: 7, funderSlug: "f-slug", orgName: "an organisation", funderName: "a funder" });
  });
});
