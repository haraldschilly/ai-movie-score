// Builds the browser libraries for the Klangbrücke studio.
//
//   cd web-vendor && npm install && npm run build
//
// Output goes to src/filmmusik/studio/static/{vendor,fonts}/ and is checked in,
// so children never need Node. Only maintainers run this after updating packages.

import { build } from "esbuild";
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const nm = join(here, "node_modules");
const staticDir = join(here, "..", "src", "filmmusik", "studio", "static");
const vendor = join(staticDir, "vendor");
const fonts = join(staticDir, "fonts");
mkdirSync(vendor, { recursive: true });
mkdirSync(fonts, { recursive: true });

const version = (pkg) => JSON.parse(readFileSync(join(nm, pkg, "package.json"), "utf8")).version;
const common = { bundle: true, format: "esm", minify: true, target: "es2022", legalComments: "eof", logLevel: "info" };

// SpessaSynth: MIDI + SoundFont synthesizer (AudioWorklet), Apache-2.0
await build({ ...common, entryPoints: [join(nm, "spessasynth_lib", "dist", "index.js")], outfile: join(vendor, "spessasynth.js") });
copyFileSync(join(nm, "spessasynth_lib", "dist", "spessasynth_processor.min.js"), join(vendor, "spessasynth_processor.min.js"));
copyFileSync(join(nm, "spessasynth_lib", "LICENSE"), join(vendor, "LICENSE-spessasynth_lib.txt"));
copyFileSync(join(nm, "spessasynth_core", "LICENSE"), join(vendor, "LICENSE-spessasynth_core.txt"));

// CodeMirror 6: code editor, MIT
await build({ ...common, entryPoints: [join(here, "codemirror-entry.js")], outfile: join(vendor, "codemirror.js") });
copyFileSync(join(nm, "@codemirror", "view", "LICENSE"), join(vendor, "LICENSE-codemirror.txt"));

// Antonio: narrow display font (LCARS look), SIL OFL 1.1
const font = join(nm, "@fontsource-variable", "antonio");
for (const f of ["antonio-latin-wght-normal.woff2", "antonio-latin-ext-wght-normal.woff2"]) {
  copyFileSync(join(font, "files", f), join(fonts, f));
}
copyFileSync(join(font, "LICENSE"), join(fonts, "LICENSE-Antonio.txt"));

writeFileSync(
  join(vendor, "VERSIONS.txt"),
  [
    `spessasynth_lib ${version("spessasynth_lib")} (spessasynth_core ${version("spessasynth_core")})`,
    `codemirror view ${version("@codemirror/view")}, state ${version("@codemirror/state")}, language ${version("@codemirror/language")}`,
    `@fontsource-variable/antonio ${version("@fontsource-variable/antonio")}`,
    "",
  ].join("\n"),
);
console.log("fertig:", vendor, fonts);
