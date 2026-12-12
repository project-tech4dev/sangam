import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { GraphEntity } from "@/features/settings/graph/graph-api";
import {
  Card,
  DroppedFacts,
  EntitiesByType,
  ErrorText,
  ExtractionResult,
  FactList,
  Field,
  Pills,
  UnmappedThemes,
} from "@/features/settings/graph/graph-ui";

const entities: GraphEntity[] = [
  { name: "Tata Trusts", type: "Funder", sangam_id: "funder:3" },
  { name: "Pratham", type: "Organization", sangam_id: null },
  { name: "Assam", type: "Location", sangam_id: "loc:1" },
  { name: "Odd", type: "Custom", sangam_id: null },
  { name: "Reading", type: "Theme", sangam_id: null },
];

describe("graph-ui", () => {
  it("Card shows its title, note and content", () => {
    render(<Card title="Search" note="Find facts"><p>body</p></Card>);
    expect(screen.getByRole("heading", { name: "Search" })).toBeInTheDocument();
    expect(screen.getByText("Find facts")).toBeInTheDocument();
    expect(screen.getByText("body")).toBeInTheDocument();
  });

  it("Field labels its input", () => {
    render(<Field label="Group"><input /></Field>);
    expect(screen.getByLabelText("Group")).toBeInTheDocument();
  });

  it("Pills and FactList say None when empty and list items otherwise", () => {
    const { unmount } = render(<><Pills items={[]} /><FactList facts={[]} /></>);
    expect(screen.getAllByText("None")).toHaveLength(2);
    unmount();
    render(<><Pills items={["a", "a"]} /><FactList facts={["f1", "f2"]} /></>);
    expect(screen.getAllByText("a")).toHaveLength(2);
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual(["a", "a", "f1", "f2"]);
  });

  it("ErrorText renders only when there is an error", () => {
    const { container, rerender } = render(<ErrorText error={null} />);
    expect(container).toBeEmptyDOMElement();
    rerender(<ErrorText error="Boom" />);
    expect(screen.getByText("Boom")).toBeInTheDocument();
  });

  it("EntitiesByType groups by ontology type first, then unknown types, marking linked entities", () => {
    render(<EntitiesByType entities={entities} />);
    const headings = screen.getAllByRole("term").map((t) => t.textContent);
    expect(headings).toEqual(["Organization (1)", "Funder (1)", "Location (1)", "Theme (1)", "Custom (1)"]);
    expect(screen.getByText("Tata Trusts ✓ funder:3")).toBeInTheDocument();
    expect(screen.getByText("Pratham")).toBeInTheDocument();
  });

  it("EntitiesByType says None for no entities", () => {
    render(<EntitiesByType entities={[]} />);
    expect(screen.getByText("None")).toBeInTheDocument();
  });

  it("DroppedFacts and UnmappedThemes hide when empty and count when not", () => {
    const { container, unmount } = render(<><DroppedFacts facts={[]} /><UnmappedThemes names={[]} /></>);
    expect(container).toBeEmptyDOMElement();
    unmount();
    render(<><DroppedFacts facts={["x"]} /><UnmappedThemes names={["Misc", "Other"]} /></>);
    expect(screen.getByText("1 facts dropped: outside the ontology")).toBeInTheDocument();
    expect(screen.getByText("2 not in the taxonomy, labelled Unmapped")).toBeInTheDocument();
    expect(screen.getByText("Misc")).toBeInTheDocument();
  });

  it("ExtractionResult counts entities, linked ones and facts", () => {
    render(<ExtractionResult entities={entities} facts={["A funds B"]} dropped={["bad"]} unmapped={["Misc"]} />);
    expect(screen.getByRole("heading", { name: "Entities (5, 2 linked to Sangam)" })).toBeInTheDocument();
    const kept = screen.getByRole("heading", { name: "Facts kept (1)" }).parentElement!;
    expect(within(kept).getByText("A funds B")).toBeInTheDocument();
    expect(screen.getByText(/1 facts dropped/)).toBeInTheDocument();
    expect(screen.getByText(/1 not in the taxonomy/)).toBeInTheDocument();
  });

  it("ExtractionResult uses the small heading style and defaults unmapped to none", () => {
    render(<ExtractionResult entities={[]} facts={[]} dropped={[]} small />);
    expect(screen.getByRole("heading", { name: "Facts kept (0)" })).toHaveClass("text-xs");
    expect(screen.queryByText(/not in the taxonomy/)).not.toBeInTheDocument();
  });
});
