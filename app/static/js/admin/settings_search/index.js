// SPDX-License-Identifier: AGPL-3.0-or-later
// What the Settings search looks through, read from the dialog itself: each
// section, card and field by the name on screen, so a new setting is found
// without being listed anywhere. data-find="…" adds words to one;
// data-find-whole keeps a card to a single entry; data-find-skip leaves
// something out. Sections shown in a frame are described by hidden
// [data-find-title] elements in the pane, and the website's screens by the
// links in [data-find-elsewhere]. Typed-in values are never read.
const shared = window.tspAdmin.settingsSearch;
const { field } = shared;

const FIELDS = "label, legend, .u-name, .form-field-block > .field-label-row, .la-field > .dynbg-modal-tone-label, "
  + "a[data-find], button[data-find]";
// Around a name but not part of it.
const NOT_NAME = "input, select, textarea, output, svg, script, [data-find-skip], .heading-help, .muted, small, .perm-info-badge, .badge, "
  + ".passphrase-row, .passphrase-tools";
const NOT_FIELD = ".mode-toggle, .module-role-label, :has(input[type=radio]), :has(input[name=confirm])";
// What a name covers, and where its result scrolls to.
const SCOPE = "label, fieldset, .special-page-subrow, .special-page-row, .form-field-block, .la-field, .data-card-col";
const CHOICE = "option, [role=radio], label:has(input[type=radio])";

function nameOf(el) {
  const copy = el.cloneNode(true);
  copy.querySelectorAll(NOT_NAME).forEach(x => x.remove());
  return copy.textContent.replace(/\s+/g, " ").trim();
}

const textOf = list => Array.from(list, x => x.textContent).join(" ");

// `rank` puts a section above a card and a card above a field when they
// fit equally well.
function entry(place, rank, title, el, extra) {
  const { find = "", about = "", options = "", prose = "", near = "", nearFind = "" } = extra;
  const [, name, aside] = title.match(/^(.*?)(\(.*\))?$/);
  return {
    ...place, el, title, rank, context: near === place.label ? "" : near,
    fields: {
      title: field(name), find: field(find), about: field(about + " " + (aside || "")), options: field(options), prose: field(prose),
      near: field(near + " " + nearFind), section: field(place.label + " " + place.words),
    },
  };
}

// The choices that belong to this name and not to a field inside it.
function choicesIn(scope) {
  return textOf(Array.from(scope.querySelectorAll(CHOICE)).filter(x => {
    const closest = x.parentElement.closest(SCOPE + ", .data-card");
    return !closest || closest === scope || !scope.contains(closest);
  }));
}

// What a field sits in: its group's name, else its card's.
function groupOf(el, scope, card) {
  const set = el.parentElement.closest("fieldset");
  const legend = set && set !== scope && set.querySelector("legend");
  if (legend) return legend.textContent.trim();
  return card ? card.title : "";
}

// Its choices, for a field that has them: not a switch's row, where they
// say who may use the module.
function choicesOf(el, scope) {
  if (scope.matches(".special-page-row, .special-page-subrow, .data-card-col")) return "";
  return scope !== el || el.matches("label") ? choicesIn(scope) : "";
}

function fieldEntry(place, el, card) {
  if (el.matches(NOT_FIELD) || el.closest("[data-find-skip], [aria-hidden=true]")) return null;
  const title = nameOf(el);
  if (!title) return null;
  const scope = el.matches("a, button") ? el : el.closest(SCOPE) || el;
  return entry(place, 0, title, scope, {
    find: el.dataset.find || scope.dataset.find,
    options: choicesOf(el, scope),
    prose: textOf(el.querySelectorAll(".help-tooltip, .muted")),
    near: groupOf(el, scope, card),
    nearFind: card ? card.el.dataset.find : "",
  });
}

function cardEntry(place, el) {
  const head = el.querySelector(".data-card-head > span");
  const title = head && nameOf(head);
  return title ? entry(place, 2.5, title, el, {
    find: el.dataset.find,
    options: choicesIn(el),
    prose: textOf(head.querySelectorAll(".help-tooltip")),
  }) : null;
}

function paneEntries(place, pane, modal) {
  const mine = sel => Array.from(pane.querySelectorAll(sel)).filter(el => el.closest(".modal") === modal);
  const cards = new Map(mine(".data-card").map(el => [el, cardEntry(place, el)]));
  const fields = mine(FIELDS).map(el => {
    const card = el.closest(".data-card");
    return card && card.matches("[data-find-whole]") ? null : fieldEntry(place, el, cards.get(card));
  });
  const framed = mine("[data-find-title]").map(el => {
    const at = entry(place, 2.5, el.dataset.findTitle, null, { find: el.dataset.find });
    at.inFrame = el.dataset.findAt;
    return at;
  });
  return [...cards.values(), ...fields, ...framed].filter(Boolean);
}

function sectionEntries(modal, tab) {
  const name = tab.dataset.tab;
  const place = { tab, label: tab.querySelector(".settings-tab-label").textContent.trim(), words: tab.dataset.find || "" };
  place.icon = tab.querySelector(".settings-tab-icon");
  const pane = name && modal.querySelector('.settings-pane[data-pane="' + name + '"]');
  const inside = pane ? paneEntries(place, pane, modal) : [];
  // A card with the section's own name (Alert Bar) is the section.
  const twin = inside.find(e => e.rank && e.title === place.label);
  const own = entry({ ...place, words: "" }, 3, place.label, null, { about: place.words });
  own.isSection = true;
  if (twin) ["find", "options", "prose"].forEach(f => { own.fields[f] = twin.fields[f]; });
  return [own, ...inside.filter(e => e !== twin)];
}

// The screens of the website, unless Modules has since turned it off or
// switched to another one.
function elsewhereEntries(modal) {
  const box = modal.querySelector("[data-find-elsewhere]");
  if (!box) return [];
  const on = modal.querySelector("[data-site-switch]:checked");
  if (modal.querySelector("[data-site-switch]") && !(on && on.form.elements.kind.value === box.dataset.kind)) return [];
  const place = { label: box.dataset.findElsewhere, words: "" };
  return Array.from(box.querySelectorAll("a"), a =>
    entry({ ...place, href: a.href, icon: a.querySelector(".icon") }, -1, a.textContent.trim(), null, { find: a.dataset.find }));
}

shared.readEntries = function (modal) {
  const seen = new Set();
  return [
    ...Array.from(modal.querySelectorAll(".settings-tab")).flatMap(tab => sectionEntries(modal, tab)),
    ...elsewhereEntries(modal),
  ].filter(e => {
    const key = [e.label, e.context, e.title, e.isSection].join("|");
    return seen.has(key) ? false : seen.add(key);
  });
};
