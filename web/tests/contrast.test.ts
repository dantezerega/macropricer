// WCAG contrast for both color schemes, read from app/globals.css.
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import path from "node:path";

const css = readFileSync(path.join(__dirname, "..", "app", "globals.css"), "utf8");

function block(selector: string): Record<string, string> {
  const i = css.indexOf(selector);
  if (i < 0) throw new Error(`missing ${selector}`);
  const body = css.slice(css.indexOf("{", i) + 1, css.indexOf("}", i));
  return Object.fromEntries([...body.matchAll(/--([\w-]+):\s*(#[0-9a-f]{6})/gi)].map((m) => [m[1], m[2]]));
}

function lum(hex: string): number {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r, g, b] = c.map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const ratio = (a: string, b: string) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};

const schemes = { light: block(":root {"), dark: block(':root[data-theme="dark"]') };

// [foreground, background, minimum]: 4.5 for text, 3 for graphics.
const pairs: [string, string, number][] = [
  ["ink", "bg", 4.5],
  ["muted", "bg", 4.5],
  ["muted", "surface", 4.5],
  ["accent", "bg", 4.5],
  ["futures", "bg", 4.5], // also used for legend text
  ["warn-ink", "warn-bg", 4.5],
  ["warn-ink", "bg", 4.5],
  ["bar", "surface", 3],
  ["accent", "surface", 3],
  ["focus", "bg", 3],
];

describe("contrast", () => {
  for (const [name, v] of Object.entries(schemes)) {
    for (const [fg, bg, min] of pairs) {
      it(`${name}: ${fg} on ${bg} >= ${min}`, () => {
        expect(ratio(v[fg], v[bg])).toBeGreaterThanOrEqual(min);
      });
    }
  }
  it("dark palette in the media query matches the explicit dark theme", () => {
    expect(block(':root:not([data-theme="light"])')).toEqual(schemes.dark);
  });
});
