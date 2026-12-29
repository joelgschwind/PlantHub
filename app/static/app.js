"use strict";
const $ = (s, root = document) => root.querySelector(s);

function showToast() {
  const box = $("#toast");
  if (box.firstElementChild) setTimeout(() => box.replaceChildren(), 5000);
}

function toast(text, bad) {
  const p = document.createElement("p");
  p.className = "toast" + (bad ? " bad" : "");
  p.textContent = text;
  $("#toast").replaceChildren(p);
  showToast();
}

// Forms marked data-swap update the page in place, so the scroll position stays.
document.addEventListener("submit", async (e) => {
  const form = e.target;
  if (form.dataset.confirm && !confirm(form.dataset.confirm)) return e.preventDefault();
  const button = e.submitter || $("button", form);
  if (!("swap" in form.dataset)) {
    if (button) setTimeout(() => { button.disabled = true; setTimeout(() => { button.disabled = false; }, 8000); });
    return;
  }
  e.preventDefault();
  if (button) button.disabled = true;
  try {
    const answer = await fetch(form.action, { method: "POST", body: new URLSearchParams(new FormData(form)) });
    if (!answer.ok) throw new Error(answer.status);
    const page = new DOMParser().parseFromString(await answer.text(), "text/html");
    $("#main").replaceWith($("#main", page));
    $("#toast").replaceWith($("#toast", page));
    showToast();
    setup();
  } catch {
    if (button) button.disabled = false;
    toast("Das hat nicht geklappt. Ist der Hub erreichbar?", true);
  }
});

document.addEventListener("click", (e) => {
  const copy = e.target.closest("[data-copy]");
  if (copy) copyText($("#" + copy.dataset.copy), copy);
  if (e.target.closest("[data-print]")) window.print();
});

document.addEventListener("change", (e) => {
  if ("autosubmit" in e.target.dataset && e.target.value) e.target.form.submit();
});

// navigator.clipboard needs HTTPS, which a home network address does not have.
function copyText(source, button) {
  const range = document.createRange(), selection = window.getSelection();
  if (source.select) { source.focus(); source.setSelectionRange(0, source.value.length); }
  else { range.selectNodeContents(source); selection.removeAllRanges(); selection.addRange(range); }
  toast(document.execCommand("copy") ? "Kopiert." : "Bitte den markierten Text von Hand kopieren.");
  button.focus({ preventScroll: true });
}

function setupList() {
  const q = $("#q"), room = $("#room");
  if (!q) return;
  const run = () => document.querySelectorAll(".tile").forEach((t) => {
    t.hidden = !t.dataset.text.includes(q.value.trim().toLowerCase()) || (room.value && t.dataset.room !== room.value);
  });
  q.addEventListener("input", run);
  room.addEventListener("change", run);
}

function setupPlace() {
  const form = $("#placeform");
  if (!form) return;
  const run = () => { form.dataset.outside = form.elements.outdoor.value; };
  form.addEventListener("change", run);
  run();
}

function setupNew() {
  const form = $("#newplant");
  if (!form) return;
  const list = JSON.parse($("#speciesdata").textContent);
  const pick = (key) => { const r = $(`[data-key="${key}"]`, form); if (r) r.checked = true; };
  $("#species").addEventListener("input", (e) => {
    const v = e.target.value.trim().toLowerCase();
    const s = list.find((x) => x.name.toLowerCase() === v || x.botanical.toLowerCase() === v);
    $("#botanical").value = s ? s.botanical : "";
    if (s) pick(s.category);
  });
  const photo = $("#photo"), preview = $("#preview"), button = $("#identify"), hits = $("#hits");
  photo.addEventListener("change", () => {
    const file = photo.files[0];
    if (!file) return;
    preview.src = URL.createObjectURL(file);
    preview.hidden = false;
    preview.onerror = () => { preview.hidden = true; };
    if (button) { button.hidden = false; $("#hint").hidden = false; hits.replaceChildren(); }
  });
  if (button) button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = "Wird erkannt …";
    try {
      const data = new FormData();
      data.append("photo", photo.files[0]);
      const answer = await (await fetch("/erkennen", { method: "POST", body: data })).json();
      if (answer.error) throw new Error(answer.error);
      if (!answer.hits.length) throw new Error("Keine Pflanze erkannt. Ein Blatt aus der Nähe hilft oft.");
      hits.replaceChildren(...answer.hits.map((h) => {
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = `${h.name} (${h.botanical}), ${h.score} %`;
        b.addEventListener("click", () => {
          $("#species").value = h.name;
          $("#botanical").value = h.botanical;
          if (!$("#name").value) $("#name").value = h.name;
          if (h.category) pick(h.category);
          toast(h.category ? "Übernommen, Kategorie ist gewählt." : "Übernommen. Bitte noch die Kategorie wählen.");
        });
        return b;
      }));
    } catch (e) {
      toast(e.message || "Erkennen hat nicht geklappt.", true);
    }
    button.disabled = false;
    button.textContent = "Pflanze erkennen";
  });
}

function setup() {
  setupList(); setupPlace(); setupNew();
  const target = location.hash && document.getElementById(location.hash.slice(1));
  if (target && target.tagName === "DETAILS") target.open = true;
}

showToast();
setup();
