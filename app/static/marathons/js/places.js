/* The fields of a place (_fields.html): the postal code goes by the name it
   has in the chosen country, and isn't asked for where there is none. */
import { $, all } from "./dom.js";

function follow(place) {
  const land = $("[name=country]", place).selectedOptions[0].dataset, part = $("[data-postal]", place);
  const input = $("input", part), label = land.label ?? "Postal code";
  part.hidden = !label;
  $("label", part).textContent = label;
  const help = [land.needed === undefined && land.label && "If you know it.", land.like && `For example ${land.like}`].filter(Boolean).join(" ");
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

all("[data-place]").forEach(place => {
  $("[name=country]", place).addEventListener("change", () => {
    $("[data-postal] .ac-problem", place)?.remove();
    follow(place);
  });
  follow(place);
});
