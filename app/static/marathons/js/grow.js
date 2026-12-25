/* A long list gets its next part as the visitor nears its end. The part comes
   from the "Show more" link below it, which does the same by hand when this
   can't. The address keeps how far down the list goes, so that coming back
   finds the place again (app/marathons/paging.py). */
import { $, all } from "./dom.js";

const AHEAD = "1400px"; // how far below the window the next part is fetched
const LESS = matchMedia("(prefers-reduced-motion: reduce)");
const rowsOf = part => $(":scope > .mx-rows", part);

/** Put the new entries in after the ones there. A day that goes on in the new
    part goes on under the heading it has. */
function add(list, fresh) {
  const last = list.lastElementChild, first = fresh.firstElementChild, added = [];
  if (last?.matches("section") && first && $("h2", last).textContent === $("h2", first).textContent) {
    added.push(...rowsOf(first).children);
    rowsOf(last).append(...added);
    first.remove();
  }
  added.push(...fresh.children);
  list.append(...fresh.children);
  return added;
}

async function read(url) {
  const answer = await fetch(url, { headers: { "X-Requested-With": "fetch" } });
  if (!answer.ok) throw new Error(answer.status);
  return new DOMParser().parseFromString(await answer.text(), "text/html");
}

/** The next part, or the whole list again when marathons came or went since:
    the parts wouldn't meet. */
async function next(end) {
  const link = $("a", end), url = new URL(link.href);
  url.searchParams.set("after", end.dataset.after);
  const page = await read(url), total = $("[data-mx-list]", page)?.dataset.total;
  if (total === end.dataset.total) return { page, whole: false };
  return { page: await read(link.href), whole: true };
}

export function startGrow(settle) {
  const seen = new IntersectionObserver(entries => {
    entries.filter(e => e.isIntersecting).forEach(e => { seen.unobserve(e.target); grow(e.target); });
  }, { rootMargin: `0px 0px ${AHEAD}` });

  function watch() {
    seen.disconnect();
    all("[data-mx-grow]:not(.has-failed)").forEach(end => seen.observe(end));
  }

  async function grow(end) {
    if (end.matches(".is-loading")) return;
    const list = $("[data-mx-list]"), { href } = $("a", end);
    end.classList.add("is-loading");
    try {
      const { page, whole } = await next(end);
      if (!end.isConnected) return; // other filters since
      const fresh = $("[data-mx-list]", page);
      if (!fresh) return location.replace(href);
      if (whole) list.replaceChildren();
      const added = add(list, fresh), more = $("[data-mx-grow]", page);
      if (more) end.replaceWith(more); else end.remove();
      history.replaceState(history.state, "", href);
      if (!LESS.matches && !whole) added.forEach(el => el.animate({ opacity: [0, 1] }, { duration: 420, easing: "ease-out" }));
      settle(list);
      watch();
    } catch {
      end.classList.remove("is-loading");
      end.classList.add("has-failed"); // the link is there to try again
    }
  }

  document.addEventListener("click", e => {
    const end = e.target.closest("[data-mx-grow] a") && e.target.closest("[data-mx-grow]");
    if (!end || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    grow(end);
  });
  for (const type of ["mx:swap", "mx:renew"]) addEventListener(type, watch);
  watch();
}
