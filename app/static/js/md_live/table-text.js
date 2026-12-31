// SPDX-License-Identifier: AGPL-3.0-or-later
// A table of the Markdown editor (md_live/) as text and as rows of cells.
"use strict";
{
  const live = window.tspMdLive;

  /** Where the lines between the columns are: not `\|`, and none in code. */
  function pipes(line) {
    const found = [];
    for (let i = 0; i < line.length; i++) {
      if (line[i] === "\\") i++;
      else if (line[i] === "|") found.push(i);
      else if (line[i] === "`") {
        const ticks = /^`+/.exec(line.slice(i))[0], end = line.indexOf(ticks, i + ticks.length);
        i = (end < 0 ? i : end) + ticks.length - 1;
      }
    }
    return found;
  }
  function split(line) {
    const text = line.trim(), at = pipes(text), cells = [];
    let from = 0;
    for (const pipe of at) { cells.push(text.slice(from, pipe)); from = pipe + 1; }
    cells.push(text.slice(from));
    if (at[0] === 0) cells.shift();
    if (at.length && at.at(-1) === text.length - 1) cells.pop();
    return cells.map(cell => cell.trim().replaceAll("\\|", "|"));
  }
  /** What someone typed in a cell, as it goes in the text. */
  function escape(cell) {
    const text = cell.replace(/\s+/g, " ").trim();
    return pipes(text).reverse().reduce((out, at) => `${out.slice(0, at)}\\${out.slice(at)}`, text);
  }

  /** `rows` of cells, the heads first, and the line under the heads (`rules`). */
  function read(text) {
    const [heads, under, ...rest] = text.split("\n");
    const rules = split(under), fill = row => rules.map((_, i) => row[i] ?? "");
    return { rules, rows: [split(heads), ...rest.map(split)].map(fill) };
  }
  function write({ rules, rows }) {
    const line = cells => `| ${cells.join(" | ")} |`;
    const [heads, ...rest] = rows.map(row => line(row.map(escape)));
    return [heads, line(rules), ...rest].join("\n");
  }
  function align(rule) {
    if (/^:-*:$/.test(rule)) return "center";
    return rule.endsWith(":") ? "right" : "";
  }
  const empty = () => ({ rules: ["---", "---"], rows: [["", ""], ["", ""]] });

  live.tableText = { align, empty, read, write };
}
