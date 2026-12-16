import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// jsdom applies no CSS, and Tailwind does not scan features/registry, so the rule must be in globals.css.
describe(".sr-only", () => {
  it("hides the chart's table from sight while screen readers still read it", () => {
    const css = readFileSync(join(__dirname, "../../../../app/globals.css"), "utf8");
    const rule = css.match(/\.sr-only\s*\{([^}]*)\}/)?.[1] ?? "";
    expect(rule).toMatch(/position:\s*absolute/);
    expect(rule).toMatch(/clip:\s*rect\(0,?\s*0,?\s*0,?\s*0\)/);
    expect(rule).not.toMatch(/display:\s*none|visibility:\s*hidden/);
  });
});
