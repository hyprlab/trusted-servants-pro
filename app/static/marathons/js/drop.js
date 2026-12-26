/* A box a file is chosen in or dropped on. */
import { $ } from "./dom.js";

export function dropZone(drop, chosen) {
  const input = $("input[type=file]", drop);
  const told = () => { if (input.files.length) chosen(input.files[0]); };
  input.addEventListener("change", told);
  for (const type of ["dragenter", "dragover"]) drop.addEventListener(type, e => { e.preventDefault(); drop.classList.add("is-over"); });
  for (const type of ["dragleave", "drop"]) drop.addEventListener(type, () => drop.classList.remove("is-over"));
  drop.addEventListener("drop", e => { e.preventDefault(); input.files = e.dataTransfer.files; told(); });
}
