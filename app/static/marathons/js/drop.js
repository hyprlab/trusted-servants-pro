/* A box a file is chosen in or dropped on. */
import { $, say } from "./dom.js";

/** Whether the chosen file may be sent; one over its field's data-max-mb is
    put back, before it is uploaded for nothing. */
export function fits(input) {
  const most = Number(input.dataset.maxMb || Infinity);
  if (!input.files.length || input.files[0].size <= most * 1024 * 1024) return true;
  input.value = "";
  say(`That picture is over ${most} MB. Save a smaller copy and try again.`, true);
  return false;
}

export function dropZone(drop, chosen) {
  const input = $("input[type=file]", drop);
  const told = () => { if (input.files.length && fits(input)) chosen(input.files[0]); };
  input.addEventListener("change", told);
  for (const type of ["dragenter", "dragover"]) drop.addEventListener(type, e => { e.preventDefault(); drop.classList.add("is-over"); });
  for (const type of ["dragleave", "drop"]) drop.addEventListener(type, () => drop.classList.remove("is-over"));
  drop.addEventListener("drop", e => { e.preventDefault(); input.files = e.dataTransfer.files; told(); });
}
