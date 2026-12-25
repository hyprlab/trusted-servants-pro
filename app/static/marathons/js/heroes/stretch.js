/* Accordion: the heading fills the window, line by line and letter by letter.
   The line and the letters at the mouse open up and the others are pressed
   together, so the whole always keeps its size. */
import { clamp, ease, near, stage } from "./stage.js";

const SIZE = 200, GAP = .055;
const WIDTHS = [50, 100, 150];
// What hangs under the line would touch the next one: it is set higher.
const HANGS = /[,;]/;

/** The words of the heading in order, each with the letters it is made of. */
function wordsOf(title) {
  const out = [];
  for (const node of title.childNodes) {
    const last = node.nodeName === "EM";
    for (const text of node.textContent.trim().split(/\s+/).filter(Boolean)) out.push({ text, last });
  }
  return out;
}

/** How wide a letter is when it is pressed, normal and stretched. */
function measurer(box) {
  const probe = document.createElement("span"), known = new Map();
  probe.className = "mx-letter";
  box.append(probe);
  return letter => {
    if (!known.has(letter)) {
      probe.textContent = letter;
      known.set(letter, WIDTHS.map(w => {
        probe.style.fontVariationSettings = `"wdth" ${w}`;
        return Math.max(1, probe.getBoundingClientRect().width);
      }));
    }
    return known.get(letter);
  };
}

/** Where a capital begins under the top of its box, how tall it is, and how
    far a comma hangs under the line. */
function capital(box) {
  const letter = Object.assign(document.createElement("span"), { className: "mx-letter", textContent: "H" });
  const foot = document.createElement("i");
  foot.style.cssText = "display: inline-block; width: 0; height: 0";
  letter.append(foot);
  box.append(letter);
  const base = foot.getBoundingClientRect().bottom - letter.getBoundingClientRect().top;
  const pen = document.createElement("canvas").getContext("2d"), style = getComputedStyle(letter);
  pen.font = `${style.fontWeight} ${SIZE}px ${style.fontFamily}`;
  const tall = pen.measureText("H").actualBoundingBoxAscent;
  const hang = pen.measureText(",").actualBoundingBoxDescent;
  letter.remove();
  return { top: base - tall, tall, hang: hang + tall * .08 };
}

/** The words in `count` lines as even as they can be. */
function split(words, count) {
  const total = words.reduce((sum, w) => sum + w.wide, 0), lines = [[]];
  let passed = 0;
  words.forEach((word, i) => {
    const left = words.length - i, room = count - lines.length;
    const middle = passed + word.wide / 2;
    if (lines.at(-1).length && room && (middle > total / count * lines.length || left <= room)) lines.push([]);
    lines.at(-1).push(word);
    passed += word.wide;
  });
  return lines;
}

/** The number of lines that needs the least stretching. */
function best(words, w, h, cap) {
  let found = null;
  for (let n = 1; n <= Math.min(words.length, 7); n++) {
    const lines = split(words, n), k = h / lines.length / cap.tall;
    const strain = Math.max(...lines.map(l => Math.abs(Math.log(w / (l.reduce((s, x) => s + x.wide, 0) * k)))));
    if (!found || strain < found.strain) found = { lines, strain };
  }
  return found.lines;
}

/** A letter as wide and tall as asked: by its own axis first, and only what
    is left by scaling. */
function shape(letter, x, y, wide, tall, cap) {
  const down = tall / cap.tall, [a, b, c] = letter.widths, want = wide / down;
  const axis = want < b ? 50 + 50 * (want - a) / (b - a) : 100 + 50 * (want - b) / (c - b);
  const width = clamp(axis, 50, 150);
  const real = width < 100 ? a + (b - a) * (width - 50) / 50 : b + (c - b) * (width - 100) / 50;
  letter.el.style.fontVariationSettings = `"wdth" ${width.toFixed(1)}`;
  const up = (cap.top + (HANGS.test(letter.el.textContent) ? cap.hang : 0)) * down;
  letter.el.style.transform = `translate(${x.toFixed(2)}px, ${(y - up).toFixed(2)}px) scale(${(wide / real).toFixed(4)}, ${down.toFixed(4)})`;
}

function setType(box, words, w, h, cap, width) {
  box.replaceChildren();
  return best(words, w, h, cap).map(line => ({
    part: 1,
    letters: line.flatMap((word, i) => [...(i ? " " : ""), ...word.text].map(text => {
      if (text === " ") return { space: true, part: 1, base: SIZE * .2 };
      const el = Object.assign(document.createElement("span"), { className: `mx-letter${word.last ? " is-last" : ""}`, textContent: text });
      box.append(el);
      return { el, widths: width(text), part: 1, base: width(text)[1] };
    })),
  }));
}

export default async function stretch(hero) {
  const title = hero.querySelector(".mx-hero-title"), words = wordsOf(title);
  if (!words.length) return;
  await document.fonts.load(`900 40px ${getComputedStyle(title).fontFamily}`).catch(() => {});
  const said = Object.assign(document.createElement("span"), { className: "mx-sr" });
  said.append(...title.childNodes);
  const box = Object.assign(document.createElement("span"), { className: "mx-type-box" });
  box.setAttribute("aria-hidden", "true");
  title.append(said, box);
  hero.classList.add("is-stretching");
  const upper = words.map(word => ({ ...word, text: word.text.toUpperCase() }));
  const cap = capital(box), width = measurer(box);
  upper.forEach(word => { word.wide = [...word.text].reduce((sum, letter) => sum + width(letter)[1], SIZE * .1); });
  const view = { w: 1, h: 1, left: 0, top: 0 }, at = { x: 0, y: 0 };
  let lines = [];

  stage(hero, {
    size() {
      Object.assign(view, { w: box.clientWidth, h: box.clientHeight });
      const outer = hero.getBoundingClientRect(), inner = box.getBoundingClientRect();
      Object.assign(view, { left: inner.left - outer.left, top: inner.top - outer.top });
      lines = setType(box, upper, view.w, view.h, cap, width);
    },
    frame(time, dt, p) {
      // Left alone, something keeps squeezing its way through the letters.
      const idle = { x: view.w * (.5 + .46 * Math.sin(time * .55)), y: view.h * (.5 + .5 * Math.sin(time * .38 + 1)) };
      const want = p.over ? { x: p.x - view.left, y: p.y - view.top } : idle, quick = p.over ? 14 : 2.4;
      at.x = ease(at.x, want.x, quick, dt);
      at.y = ease(at.y, want.y, quick, dt);
      const gap = view.h * GAP / lines.length, room = view.h - gap * (lines.length - 1);
      const sum = lines.reduce((s, l) => s + l.part, 0);
      let y = 0;
      for (const line of lines) {
        const tall = room * line.part / sum, whole = line.letters.reduce((s, l) => s + l.base * l.part, 0);
        const inLine = near(y + tall / 2 - at.y, view.h * .26);
        let x = 0;
        for (const letter of line.letters) {
          const wide = view.w * letter.base * letter.part / whole;
          if (!letter.space) shape(letter, x, y, wide * .985, tall, cap);
          const close = near(x + wide / 2 - at.x, view.w * .085);
          letter.part = ease(letter.part, letter.space ? 1 : .7 + close * (.5 + 1.75 * inLine), 9, dt);
          x += wide;
        }
        line.part = ease(line.part, .55 + inLine * 1.5, 7, dt);
        y += tall + gap;
      }
    },
  });
}
