import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const dir = join(__dirname, "../../../../../public/geo");
const read = (name: string) => readFileSync(join(dir, name));
const load = (name: string) => JSON.parse(read(name).toString("utf8")).features;

describe("boundary files", () => {
  it("every state has a unique LGD code and a name", () => {
    const states = load("states.geojson");
    expect(states).toHaveLength(36);
    const codes = states.map((f: any) => f.properties.lgd);
    expect(new Set(codes).size).toBe(36);
    for (const f of states) {
      expect(Number.isInteger(f.properties.lgd)).toBe(true);
      expect(f.properties.name).toBeTruthy();
      expect(Object.keys(f.properties).sort()).toEqual(["lgd", "name"]);
    }
  });

  it("every district has a unique LGD code, a name and its state's code", () => {
    const stateCodes = new Set(load("states.geojson").map((f: any) => f.properties.lgd));
    const districts = load("districts.geojson");
    expect(districts.length).toBeGreaterThanOrEqual(780);
    // lgd 0 marks the two districts in Pakistan-administered Kashmir, which LGD gives no code.
    const coded = districts.filter((f: any) => f.properties.lgd !== 0);
    expect(districts.length - coded.length).toBe(2);
    expect(new Set(coded.map((f: any) => f.properties.lgd)).size).toBe(coded.length);
    for (const f of districts) {
      expect(Number.isInteger(f.properties.lgd)).toBe(true);
      expect(f.properties.name).toBeTruthy();
      expect(stateCodes.has(f.properties.st)).toBe(true);
      expect(Object.keys(f.properties).sort()).toEqual(["lgd", "name", "st"]);
    }
  });

  it("the district file stays under 1.5 MB gzipped", () => {
    expect(gzipSync(read("districts.geojson")).length).toBeLessThan(1.5e6);
  });
});
