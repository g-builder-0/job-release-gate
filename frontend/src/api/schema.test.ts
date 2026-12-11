// Slice 5 case 6: the committed types match openapi.yaml (D-064). All data is synthetic.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const root = resolve(import.meta.dirname, "../..");

test("committed API types are generated from the current openapi.yaml", () => {
  const out = join(mkdtempSync(join(tmpdir(), "jrg-types-")), "schema.d.ts");
  execFileSync(process.execPath, [
    join(root, "node_modules/openapi-typescript/bin/cli.js"),
    join(root, "../openapi.yaml"),
    "-o",
    out,
  ], { stdio: "pipe" });

  const normalize = (text: string) => text.replace(/\r\n/g, "\n");
  expect(
    normalize(readFileSync(join(root, "src/api/schema.d.ts"), "utf-8")),
    "src/api/schema.d.ts is out of date. Regenerate it with: npm.cmd run gen:api",
  ).toBe(normalize(readFileSync(out, "utf-8")));
}, 30_000);
