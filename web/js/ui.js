// Reusable interface pieces: poster, chips, half-star rating, dialogs, toasts.
import { h, avatarColor, initial } from "./util.js";
import { t } from "./i18n.js";

// -------------------------------------------------------------------- poster

/** A poster image that falls back to a clapperboard when it is missing or broken. */
export function poster(movie, className = "") {
  const box = h("div", { class: `poster ${className}`.trim() });
  const fallback = () => {
    box.replaceChildren(h("span", { class: "poster-fallback", "aria-hidden": "true" }, "🎬"));
  };

  const src = String(movie.Poster || "");

  if (src.startsWith("data:") || /^https?:\/\//.test(src)) {
    const img = h("img", { src, alt: t("Poster of {title}", { title: movie.Title }), loading: "lazy", decoding: "async" });
    img.addEventListener("error", fallback, { once: true });
    box.append(img);
  } else {
    fallback();
  }

  return box;
}

export function avatar(name, size = 48) {
  return h("div", {
    class: "avatar",
    style: { width: `${size}px`, height: `${size}px`, background: avatarColor(name), fontSize: `${Math.round(size * 0.44)}px` },
    "aria-hidden": "true",
  }, initial(name));
}

// --------------------------------------------------------------------- chips

/**
 * A row of selectable chips (like radio buttons).
 * Returns the element; it has .value (get/set) and fires onChange(value).
 */
export function chips(options, value, onChange) {
  const row = h("div", { class: "chips", role: "radiogroup" });
  let current = value;

  const buttons = options.map(([optionValue, label]) =>
    h("button", {
      type: "button", class: "chip", role: "radio",
      onclick: () => select(optionValue, true),
    }, label)
  );

  function select(next, notify) {
    current = next;
    options.forEach(([optionValue], index) => {
      const on = optionValue === current;
      buttons[index].classList.toggle("on", on);
      buttons[index].setAttribute("aria-checked", on ? "true" : "false");
    });
    if (notify && onChange) onChange(current);
  }

  Object.defineProperty(row, "value", {
    get: () => current,
    set: (next) => select(next, false),
  });

  row.append(...buttons);
  select(value, false);
  return row;
}

// --------------------------------------------------------------- half stars

const STAR_PATH = "M12 2.2l2.9 6.3 6.9.7-5.2 4.6 1.5 6.8L12 17.1 5.9 20.6l1.5-6.8L2.2 9.2l6.9-.7z";

function starSvg(fill) {
  // fill: 0 empty, 0.5 half, 1 whole
  const id = `half-${Math.random().toString(36).slice(2, 9)}`;
  const body = fill === 0.5
    ? `<defs><clipPath id="${id}"><rect x="0" y="0" width="12" height="24"/></clipPath></defs>
       <path d="${STAR_PATH}" class="star-empty"/>
       <path d="${STAR_PATH}" class="star-full" clip-path="url(#${id})"/>`
    : `<path d="${STAR_PATH}" class="${fill === 1 ? "star-full" : "star-empty"}"/>`;

  const wrapper = document.createElement("span");
  wrapper.innerHTML = `<svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true">${body}</svg>`;
  return wrapper.firstElementChild;
}

/**
 * Five stars for a rating of 0-10 in half-star steps. Tap the left half of a
 * star for a half star (1 point), the right half for a whole star (2 points);
 * tap the same spot again to clear. Has .value (a number 0-10) and onChange.
 */
export function starRating(initialValue, onChange) {
  let points = Math.max(0, Math.min(10, Math.round(Number(initialValue) || 0)));

  const row = h("div", { class: "stars", role: "slider", "aria-valuemin": "0", "aria-valuemax": "10", tabindex: "0" });
  const cells = Array.from({ length: 5 }, () => h("span", { class: "star" }));
  row.append(...cells);

  function draw() {
    cells.forEach((cell, index) => {
      const here = points - index * 2;
      cell.replaceChildren(starSvg(here >= 2 ? 1 : here === 1 ? 0.5 : 0));
    });
    row.setAttribute("aria-valuenow", String(points));
    row.dataset.points = String(points);
  }

  function pointsAt(event) {
    const bounds = row.getBoundingClientRect();
    const x = Math.max(0, Math.min(bounds.width - 1, event.clientX - bounds.left));
    const cell = bounds.width / 5;
    const star = Math.floor(x / cell);
    const leftHalf = x - star * cell < cell / 2;
    return star * 2 + (leftHalf ? 1 : 2);
  }

  row.addEventListener("click", (event) => {
    const next = pointsAt(event);
    points = next === points ? 0 : next;
    draw();
    if (onChange) onChange(points);
  });

  row.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight" || event.key === "ArrowUp") points = Math.min(10, points + 1);
    else if (event.key === "ArrowLeft" || event.key === "ArrowDown") points = Math.max(0, points - 1);
    else return;
    event.preventDefault();
    draw();
    if (onChange) onChange(points);
  });

  Object.defineProperty(row, "value", {
    get: () => points,
    set: (next) => { points = Math.max(0, Math.min(10, Math.round(Number(next) || 0))); draw(); },
  });

  draw();
  return row;
}

/** The same rating as a short text: 7 -> "★★★½☆". */
export function starsText(value) {
  const points = Math.max(0, Math.min(10, Math.round(Number(value) || 0)));
  const whole = Math.floor(points / 2);
  const half = points % 2;
  return "★".repeat(whole) + (half ? "½" : "") + "☆".repeat(5 - whole - half);
}

// ------------------------------------------------------------------- toasts

let toastTimer = null;

export function toast(message) {
  let el = document.getElementById("toast");
  if (!el) {
    el = h("div", { id: "toast", role: "status", "aria-live": "polite" });
    document.body.append(el);
  }
  el.textContent = message;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
}

// ------------------------------------------------------------------ dialogs

function overlay(content) {
  const layer = h("div", { class: "overlay" }, content);
  document.body.append(layer);
  requestAnimationFrame(() => layer.classList.add("show"));
  return layer;
}

function closeOverlay(layer) {
  layer.classList.remove("show");
  setTimeout(() => layer.remove(), 160);
}

/** Ask a yes/no question. Resolves to true or false. */
export function confirmDialog(title, message, { confirmText = t("OK"), danger = false } = {}) {
  return new Promise((resolve) => {
    let layer;
    const finish = (answer) => { closeOverlay(layer); resolve(answer); };

    layer = overlay(
      h("div", { class: "dialog", role: "alertdialog", "aria-modal": "true" },
        h("h2", {}, title),
        h("p", {}, message),
        h("div", { class: "dialog-actions" },
          h("button", { type: "button", class: "btn", onclick: () => finish(false) }, t("Cancel")),
          h("button", { type: "button", class: `btn ${danger ? "danger" : "primary"}`, onclick: () => finish(true) }, confirmText)
        )
      )
    );
  });
}

/**
 * A dialog with password boxes. `fields` is [[key, label], ...]; `onSubmit(values)`
 * returns an error message to show (and keep the dialog open) or "" to close it.
 */
export function formDialog(title, message, fields, submitText, onSubmit, { danger = false } = {}) {
  return new Promise((resolve) => {
    let layer;
    const inputs = {};
    const error = h("p", { class: "error", role: "alert" });

    const finish = (done) => { closeOverlay(layer); resolve(done); };

    async function submit() {
      error.textContent = "";
      const values = Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.value]));
      const problem = await onSubmit(values);
      if (problem) error.textContent = problem;
      else finish(true);
    }

    const fieldRows = fields.map(([key, label]) => {
      const input = h("input", {
        type: "password", autocomplete: "off", "aria-label": label, class: "input",
        onkeydown: (event) => { if (event.key === "Enter") submit(); },
      });
      inputs[key] = input;
      return h("label", { class: "field" }, h("span", {}, label), input);
    });

    layer = overlay(
      h("div", { class: "dialog", role: "dialog", "aria-modal": "true" },
        h("h2", {}, title),
        message ? h("p", {}, message) : null,
        fieldRows,
        error,
        h("div", { class: "dialog-actions" },
          h("button", { type: "button", class: "btn", onclick: () => finish(false) }, t("Cancel")),
          h("button", { type: "button", class: `btn ${danger ? "danger" : "primary"}`, onclick: submit }, submitText)
        )
      )
    );

    setTimeout(() => Object.values(inputs)[0]?.focus(), 50);
  });
}

/** A bottom sheet with a list of choices. Resolves to the chosen value, or null. */
export function chooseSheet(title, options, current) {
  return new Promise((resolve) => {
    let layer;
    const finish = (value) => { closeOverlay(layer); resolve(value); };

    layer = overlay(
      h("div", { class: "sheet", role: "dialog", "aria-modal": "true" },
        h("h2", {}, title),
        options.map(([value, label]) =>
          h("button", {
            type: "button", class: `sheet-item ${value === current ? "on" : ""}`.trim(),
            onclick: () => finish(value),
          }, h("span", { class: "tick" }, value === current ? "✓" : ""), label)
        )
      )
    );

    layer.addEventListener("click", (event) => { if (event.target === layer) finish(null); });
  });
}

/**
 * A sheet listing every match for a search, each with its poster, to pick one.
 * `first` is what searchTitles() returned; `loadMore(page)` returns the next
 * page the same way (or null on failure); `isTaken(title)` says whether the
 * library already has that title. Resolves to the chosen match, or null.
 */
export function chooseMatch({ name, first, loadMore, isTaken }) {
  return new Promise((resolve) => {
    let layer;
    let shown = 0;
    let total = first.total;
    let page = 1;
    let loading = false;

    const finish = (value) => { closeOverlay(layer); resolve(value); };

    const list = h("div", { class: "results" });
    const summary = h("p", { class: "results-summary" });
    const moreButton = h("button", { type: "button", class: "btn block", onclick: () => more() }, t("Show more results"));

    function row(match) {
      const kind = String(match.Type || "");
      const details = [match.Year, t(kind.charAt(0).toUpperCase() + kind.slice(1))].filter(Boolean).join(" • ");

      return h("button", { type: "button", class: "result", onclick: () => finish(match) },
        poster({ Poster: match.Poster, Title: match.Title }, "thumb"),
        h("div", { class: "result-text" },
          h("strong", { dir: "auto" }, match.Title),
          h("span", {}, details),
          isTaken(match.Title) ? h("em", {}, t("Already in your library (the year will be added)")) : null
        )
      );
    }

    function update() {
      summary.textContent = t("{total} matches for \u201c{name}\u201d. Showing {shown}, the best-known first.", { total, name, shown });
      moreButton.hidden = shown >= total;
    }

    const listed = new Set();

    function addRows(items) {
      const fresh = items.filter((match) => !listed.has(match.imdbID));
      for (const match of fresh) { listed.add(match.imdbID); list.append(row(match)); }
      shown += fresh.length;
      update();
    }

    async function more() {
      if (loading) return;
      loading = true;
      moreButton.textContent = t("Loading...");

      const result = await loadMore(page + 1);

      loading = false;
      moreButton.textContent = t("Show more results");

      if (!result) {
        summary.textContent = t("Could not load more. Please try again.");
        return;
      }

      page += 1;
      total = result.total;
      addRows(result.results);
    }

    layer = overlay(
      h("div", { class: "sheet tall", role: "dialog", "aria-modal": "true" },
        h("h2", {}, t("Which one?")),
        summary,
        list,
        moreButton,
        h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: () => finish(null) }, t("Cancel"))
      )
    );

    layer.addEventListener("click", (event) => { if (event.target === layer) finish(null); });
    addRows(first.results);
  });
}

/**
 * "Surprise me": shows one movie picked by `pick()` (which returns a different one each time it is
 * called). Resolves to the movie to open, or null when the sheet is closed.
 */
export function surpriseSheet(pick) {
  return new Promise((resolve) => {
    let layer;
    const finish = (value) => { closeOverlay(layer); resolve(value); };
    const body = h("div", { class: "surprise" });
    const sheet = h("div", { class: "sheet", role: "dialog", "aria-modal": "true" }, h("h2", {}, t("Tonight's pick")), body);
    let current = null;

    function show() {
      current = pick();
      const genre = String(current.Genre || "").split(",")[0].trim();
      const sub = [current.Year, genre ? t(genre) : ""].filter(Boolean).join(" \u2022 ");
      body.replaceChildren(
        h("div", { class: "surprise-card" },
          poster(current, "thumb big"),
          h("div", { class: "result-text" },
            h("strong", { dir: "auto" }, current.Title),
            h("span", {}, sub),
            current.IMDB ? h("span", {}, `IMDb ${current.IMDB}`) : null)),
        h("button", { type: "button", class: "btn primary block", onclick: () => finish(current) }, t("Open")),
        h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: show }, t("Pick another")),
        h("button", { type: "button", class: "btn link block", style: { marginTop: "6px" }, onclick: () => finish(null) }, t("Close"))
      );
    }

    layer = overlay(sheet);
    layer.addEventListener("click", (event) => { if (event.target === layer) finish(null); });
    show();
  });
}
