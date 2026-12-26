/* The fields of a place (_fields.html): the postal code goes by the name it
   has in the chosen country, and isn't asked for where there is none. A group
   that only meets online may leave it out. */
import { $, all } from "./dom.js";

function follow(place) {
  const land = $("[name=country]", place).selectedOptions[0].dataset, part = $("[data-postal]", place);
  const input = $("input", part), label = land.label ?? "Postal code";
  part.hidden = !label;
  $("label", part).textContent = label;
  const inPerson = $("[name=meets_in_person]")?.checked ?? true;
  const help = [!(inPerson && land.needed !== undefined) && land.label && "Not required.", land.like && `For example ${land.like}`].filter(Boolean).join(" ");
  let line = $(".ac-help", part);
  if (!line) {
    line = document.createElement("p");
    line.className = "ac-help";
    line.id = "postal_code-help";
    input.after(line);
    input.setAttribute("aria-describedby", line.id);
  }
  line.textContent = help;
}

document.addEventListener("change", e => {
  const place = e.target.name === "country" && e.target.closest("[data-place]");
  if (place) {
    $("[data-postal] .ac-problem", place)?.remove();
    follow(place);
  }
  if (e.target.name === "meets_in_person") startPlaces();
});

/** Say what each place on the page asks for. */
export function startPlaces() { all("[data-place]").forEach(follow); }
startPlaces();
