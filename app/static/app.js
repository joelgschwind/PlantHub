"use strict";
const $ = (s, root = document) => root.querySelector(s);

let toastTimer, tab = "", day = "0";

function showToast() {
  const box = $("#toast");
  clearTimeout(toastTimer);
  // Messages with an undo button stay longer.
  if (box.firstElementChild) toastTimer = setTimeout(() => box.replaceChildren(), $("button", box) ? 8000 : 5000);
}

function toast(text, bad) {
  const box = document.createElement("div"), p = document.createElement("p");
  box.className = "toast" + (bad ? " bad" : "");
  p.textContent = text;
  box.append(p);
  $("#toast").replaceChildren(box);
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
  // Read the form first: a disabled button would not send its own value.
  const body = new URLSearchParams(new FormData(form, e.submitter));
  if (button) button.disabled = true;
  try {
    const answer = await fetch(form.action, { method: "POST", body });
    if (!answer.ok) throw new Error(answer.status);
    const page = new DOMParser().parseFromString(await answer.text(), "text/html");
    const open = $("dialog[open]");
    if (open) open.close();
    const update = () => {
      $("#main").replaceWith($("#main", page));
      $("#toast").replaceWith($("#toast", page));
      showToast();
      setup();
    };
    if (document.startViewTransition) document.startViewTransition(update); else update();
  } catch {
    if (button) button.disabled = false;
    toast("Das hat nicht geklappt. Ist der Hub erreichbar?", true);
  }
});

document.addEventListener("click", (e) => {
  const opener = e.target.closest("[data-open]");
  if (opener) openSheet(opener.dataset.open);
  // A click on the dark area around a sheet hits the dialog element itself.
  if (e.target.closest("[data-close]") || e.target.matches("dialog")) e.target.closest("dialog").close();
  const tabButton = e.target.closest("[data-tab]");
  if (tabButton) { tab = tabButton.dataset.tab; showTab(); }
  const dayButton = e.target.closest("[data-day]");
  if (dayButton) { day = dayButton.dataset.day; showDay(); }
  const copy = e.target.closest("[data-copy]");
  if (copy) copyText($("#" + copy.dataset.copy), copy);
  if (e.target.closest("[data-print]")) window.print();
});

document.addEventListener("change", (e) => {
  if ("autosubmit" in e.target.dataset && e.target.value) {
    if (e.target.type === "file") toast("Foto wird gespeichert …");
    e.target.form.submit();
  }
});

// navigator.clipboard needs HTTPS, which a home network address does not have.
function copyText(source, button) {
  const range = document.createRange(), selection = window.getSelection();
  if (source.setSelectionRange) { source.focus(); source.setSelectionRange(0, source.value.length); }
  else { range.selectNodeContents(source); selection.removeAllRanges(); selection.addRange(range); }
  toast(document.execCommand("copy") ? "Kopiert." : "Bitte den markierten Text von Hand kopieren.");
  button.focus({ preventScroll: true });
}

function openSheet(id) {
  const sheet = document.getElementById(id), open = $("dialog[open]");
  if (!sheet || sheet.tagName !== "DIALOG") return;
  if (open) open.close();
  sheet.showModal();
}

function select(name, value, panel) {
  if (!$(`[data-${name}="${value}"]`)) return false;
  document.querySelectorAll(`[data-${name}]`).forEach((b) => b.setAttribute("aria-selected", b.dataset[name] === value));
  document.querySelectorAll(`[data-${panel}]`).forEach((p) => { p.hidden = p.dataset[panel] !== value; });
  return true;
}
const showTab = () => tab && select("tab", tab, "tabpanel");
const showDay = () => select("day", day, "panel");

// Tapping a day shows only that day, tapping it again shows the whole month.
function setupCalendar() {
  const box = $("#calendar");
  if (!box) return;
  const show = (date) => {
    box.querySelectorAll("[data-date]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.date === date));
    box.querySelectorAll(".agenda li").forEach((li) => { li.hidden = date ? li.id !== "d" + date : !("default" in li.dataset); });
    $("#allDays").hidden = !date;
    if (date) document.getElementById("d" + date).scrollIntoView({ block: "nearest" });
  };
  box.addEventListener("click", (e) => {
    const cell = e.target.closest("[data-date]");
    if (cell) show(cell.getAttribute("aria-pressed") === "true" ? "" : cell.dataset.date);
    if (e.target.closest("#allDays")) show("");
  });
}

// Arrow keys move between tabs, as screen reader users expect.
document.addEventListener("keydown", (e) => {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key], button = e.target.closest("[role=tab]");
  if (!step || !button) return;
  const all = [...button.parentElement.children], next = all[(all.indexOf(button) + step + all.length) % all.length];
  next.focus();
  next.click();
});

function setupList() {
  const q = $("#q");
  if (!q) return;
  let room = "";
  const run = () => {
    let hits = 0;
    document.querySelectorAll(".tile").forEach((t) => {
      t.hidden = !t.dataset.text.includes(q.value.trim().toLowerCase()) || (room && t.dataset.room !== room);
      hits += !t.hidden;
    });
    $("#nohits").hidden = hits > 0;
  };
  q.addEventListener("input", run);
  document.querySelectorAll("#rooms button").forEach((b) => b.addEventListener("click", () => {
    room = b.dataset.room;
    document.querySelectorAll("#rooms button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    run();
  }));
}

// Without JavaScript all steps show as one long form.
function setupSteps(form) {
  const steps = [...form.querySelectorAll("[data-step]")], marks = document.querySelectorAll(".progress li");
  const prev = $("#prev"), next = $("#next"), save = $("#save");
  let at = 0;
  const show = (n) => {
    at = n;
    steps.forEach((s, i) => { s.hidden = i !== n; });
    marks.forEach((m, i) => m.classList.toggle("on", i <= n));
    prev.hidden = n === 0;
    next.hidden = n === steps.length - 1;
    save.hidden = !next.hidden;
    window.scrollTo(0, 0);
    form.dispatchEvent(new CustomEvent("step", { detail: n }));
  };
  const forward = () => {
    const bad = [...steps[at].querySelectorAll("input,select")].find((x) => !x.checkValidity());
    if (!bad) return show(at + 1);
    if (bad.type === "radio") toast("Bitte eine Kategorie wählen. «Weiss nicht» geht auch.", true);
    else bad.reportValidity();
  };
  next.addEventListener("click", forward);
  prev.addEventListener("click", () => show(at - 1));
  form.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.tagName === "INPUT" && at < steps.length - 1) { e.preventDefault(); forward(); }
  });
  show(0);
}

const LIGHT = ["", "schattig", "halbschattig", "hell", "sonnig"];

const DECIDES = ["outdoor", "window", "large_window", "distance_cm", "curtain", "covered"];

function setupPlace() {
  const form = $("#placeform");
  if (!form) return;
  const field = form.elements.months, cells = [...form.querySelectorAll(".band button")];
  let turn = 0, waiting = null;
  const level = (cell) => Number(cell.dataset.level);
  const outside = () => form.elements.outdoor.value === "1";
  const paint = (levels) => {
    cells.forEach((cell, i) => {
      cell.dataset.level = levels[i];
      cell.className = "l" + levels[i];
      cell.setAttribute("aria-label", `${cell.dataset.name}: ${LIGHT[levels[i]]}, ändern`);
    });
    $("#lightauto").hidden = !field.value;
    $("#lighttext").textContent = field.value ? "Licht, von dir angepasst" : "Licht, geschätzt";
  };
  const byHand = (levels) => { turn++; field.value = levels.join(","); paint(levels); };
  const suggest = async () => {
    const now = ++turn, data = new FormData(form), query = new URLSearchParams();
    if (field.value || !form.elements.window.value) return;
    DECIDES.forEach((k) => query.set(k, data.get(k) || ""));
    try {
      const answer = await fetch("/plaetze/licht?" + query);
      if (answer.ok) { const levels = await answer.json(); if (now === turn) paint(levels); }
    } catch { /* the estimate is made again when saving */ }
  };
  const run = () => {
    form.dataset.outside = form.elements.outdoor.value;
    form.dataset.window = form.elements.window.value;
    $("#licht").hidden = !form.elements.window.value;
  };
  form.addEventListener("change", (e) => {
    run();
    // "Hell" exists only in rooms.
    if (e.target.name === "outdoor" && outside() && field.value) byHand(cells.map((c) => level(c) === 3 ? 2 : level(c)));
    if (DECIDES.includes(e.target.name)) waiting = suggest();
  });
  form.addEventListener("click", async (e) => {
    const cell = e.target.closest(".band button"), all = e.target.closest("[data-all]");
    if (cell) await waiting;  // leaving the distance field may just have started a new estimate
    if (cell) byHand(cells.map((c) => {
      if (c !== cell) return level(c);
      const next = level(c) % 4 + 1;
      return next === 3 && outside() ? 4 : next;
    }));
    if (all) byHand(cells.map(() => all.dataset.all));
    if (e.target.closest("#lightauto")) { field.value = ""; paint(cells.map(level)); waiting = suggest(); }
  });
  run();
  paint(cells.map(level));
  suggest();
}

function setupNew() {
  const form = $("#newplant");
  if (!form) return;
  setupSteps(form);
  const list = JSON.parse($("#speciesdata").textContent), byName = new Map();
  // Main names win over aliases that another species shares.
  list.forEach((s) => s.aliases.forEach((a) => byName.set(a.toLowerCase(), s)));
  list.forEach((s) => [s.name, s.botanical].forEach((n) => byName.set(n.toLowerCase(), s)));
  const pick = (key) => { const r = $(`[data-key="${key}"]`, form); if (r) r.checked = true; };
  const known = () => {
    const s = byName.get($("#species").value.trim().toLowerCase());
    $("#botanical").value = s ? s.botanical : "";
    if (s) pick(s.category);
  };
  $("#species").addEventListener("input", known);
  // A name such as "Bergpalme" already tells the species.
  $("#name").addEventListener("change", (e) => {
    const s = byName.get(e.target.value.trim().toLowerCase());
    if (s && !$("#species").value) { $("#species").value = s.name; known(); }
  });
  setupSpots(form);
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
    $("span", button).textContent = "Wird erkannt …";
    try {
      const data = new FormData();
      data.append("photo", photo.files[0]);
      const answer = await (await fetch("/erkennen", { method: "POST", body: data })).json();
      if (answer.error) throw new Error(answer.error);
      if (!answer.hits.length) throw new Error("Keine Pflanze erkannt. Ein Blatt aus der Nähe hilft oft.");
      hits.replaceChildren(...answer.hits.map((h) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "soft";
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
    $("span", button).textContent = "Pflanze erkennen";
  });
}

// Shows the best places for the chosen plant in the last step.
function setupSpots(form) {
  const box = $("#spots"), place = $("#place"), why = $("#why");
  let all = [];
  const mark = () => {
    box.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.value === place.value));
    const at = all.find((x) => String(x.id) === place.value);
    why.textContent = at ? at.reason : "";
    why.hidden = !at || !!$("[aria-pressed=true]", box);  // the button already says why
  };
  place.addEventListener("change", mark);
  form.addEventListener("step", async (e) => {
    const category = new FormData(form).get("category_id");
    if (e.detail !== 2 || !category || place.options.length < 2) return;
    const query = new URLSearchParams({ category_id: category, species: $("#species").value, botanical: $("#botanical").value });
    try {
      const answer = await fetch("/plaetze/empfehlung?" + query);
      if (!answer.ok) return;
      all = await answer.json();
    } catch { return; }
    const best = all.filter((x) => x.good).slice(0, 3), title = document.createElement("p");
    title.className = "note";
    title.textContent = best.length ? "Hier passt sie am besten:" : "Keiner eurer Plätze passt ganz. Am ehesten:";
    box.replaceChildren(title, ...(best.length ? best : all.slice(0, 2)).map((x) => {
      const b = document.createElement("button"), name = document.createElement("b"), text = document.createElement("small");
      b.type = "button";
      b.value = x.id;
      name.textContent = x.name + (x.room ? ", " + x.room : "");
      text.textContent = x.reason;
      b.append(name, text);
      b.addEventListener("click", () => { place.value = b.value; mark(); });
      return b;
    }));
    box.hidden = false;
    mark();
  });
}

function setupNames() {
  const add = $("#addname");
  if (!add) return;
  add.hidden = false;
  add.addEventListener("click", () => {
    const label = document.createElement("label"), input = document.createElement("input");
    input.name = "names";
    input.maxLength = 40;
    label.append("Weitere Person", input);
    $("#names").append(label);
    input.focus();
  });
}

function setup() {
  setupList(); setupPlace(); setupNew(); setupNames(); setupCalendar(); showTab(); showDay();
}

// Links such as /pflanzen/3#umtopfen or /einstellungen#backup open the right part.
function openTarget() {
  const target = location.hash && document.getElementById(location.hash.slice(1));
  if (!target) return;
  if (target.tagName === "DETAILS") { target.open = true; target.scrollIntoView(); }
  if (target.tagName === "DIALOG") { openSheet(target.id); history.replaceState(null, "", location.pathname); }
}

showToast();
setup();
openTarget();
window.addEventListener("hashchange", openTarget);
