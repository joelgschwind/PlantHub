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
  setupSteps(form);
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
