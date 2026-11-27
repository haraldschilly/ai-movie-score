// Find out where a position in a .ly file lives musically: which voice
// variable, which staff (German instrument name) and roughly which bar.
// Works for files written like AGENTS.md asks (one variable per voice,
// bar checks `|` at the end of bars, multi-bar rests `R1*4`).

const stripComment = (line) => line.replace(/%.*$/, "");

export function locate(source, line, col = 0) {
  const lines = source.split("\n");
  let variable = null;
  let start = 0;
  for (let i = Math.min(line, lines.length) - 1; i >= 0; i--) {
    const m = lines[i].match(/^([A-Za-z]+)\s*=/);
    if (m) {
      variable = m[1];
      start = i;
      break;
    }
  }

  let bar = 1;
  for (let i = start; i <= line - 1 && i < lines.length; i++) {
    let text = stripComment(lines[i]);
    if (i === line - 1) text = text.slice(0, col);
    for (const m of text.matchAll(/R\d*\.*\*(\d+)(\s*\|)?|\|/g)) {
      bar += m[0] === "|" ? 1 : Number(m[1]);
    }
  }

  let staff = null;
  if (variable) {
    const ref = new RegExp(`\\\\${variable}\\b`);
    for (const l of lines) {
      if (!ref.test(l) || /^\s*[A-Za-z]+\s*=/.test(l)) continue;
      const name = l.match(/instrumentName\s*=\s*"([^"]*)"/);
      if (name) {
        staff = name[1];
        break;
      }
    }
  }
  const isVoice = variable && !["global", "musik", "music"].includes(variable);
  return { variable, staff: staff || (isVoice ? variable : null), bar: isVoice ? bar : null, line, col };
}

/** "Takt 5 · Horn · Zeile 38" */
export function describe(loc) {
  return [loc.bar ? `Takt ${loc.bar}` : null, loc.staff, `Zeile ${loc.line}`].filter(Boolean).join(" · ");
}

/** The note token starting at `col` in a line, for highlighting. */
export function tokenEnd(lineText, col) {
  const m = lineText.slice(col).match(/^(?:[a-gRrs](?:[a-z]*)|<[^>]*>)[',]*\d*\.*(?::\d+)?/);
  return col + (m ? m[0].length : 1);
}
