// The main screen: search, filter, sort and the poster grid.
import { h, debounce } from "../util.js";
import { t } from "../i18n.js";
import { poster, chips, chooseSheet, surpriseSheet, toast } from "../ui.js";
import { FILTERS, SORTS, view, allTags } from "../movies.js";
import { state, toggleFavorite } from "../state.js";
import { tabShell, go } from "../shell.js";

export function renderLibrary(root) {
  const { ui } = state;

  const subtitle = h("small", {});
  const grid = h("div", { class: "grid", role: "list" });
  const emptyBox = h("div", { class: "empty", hidden: true });
  const scroller = h("div", { class: "scroll" }, grid, emptyBox);

  // ---- search
  const clear = h("button", { type: "button", class: "clear", "aria-label": t("Clear search"), hidden: !ui.query,
    onclick: () => { search.value = ""; ui.query = ""; clear.hidden = true; draw(); search.focus(); } }, "✕");

  const search = h("input", {
    type: "search", placeholder: t("Search movies..."), "aria-label": t("Search movies"),
    value: ui.query, autocomplete: "off", enterkeyhint: "search", dir: "auto",
  });

  const redraw = debounce(() => draw(), 120);
  search.addEventListener("input", () => { ui.query = search.value; clear.hidden = !search.value; redraw(); });

  // ---- filter and sort
  const filterChips = chips(FILTERS, ui.filter, (value) => { ui.filter = value; draw(); });
  const sortButton = h("button", { type: "button", class: "sort-btn", "aria-label": t("Sort"),
    onclick: async () => {
      const choice = await chooseSheet(t("Sort by"), SORTS, ui.sort);
      if (choice) { ui.sort = choice; updateSortLabel(); draw(); }
    } });

  // "Surprise me": a random movie you have not seen yet (your "Later" list first)
  let lastPick = "";
  const randomMovie = () => {
    const later = state.movies.filter((movie) => movie.status === "Later");
    const unseen = state.movies.filter((movie) => movie.status !== "Saw");
    const pool = later.length ? later : unseen.length ? unseen : state.movies;
    const choices = pool.length > 1 ? pool.filter((movie) => movie.Title !== lastPick) : pool;
    const movie = choices[Math.floor(Math.random() * choices.length)];
    lastPick = movie.Title;
    return movie;
  };
  const diceButton = h("button", { type: "button", class: "sort-btn dice", "aria-label": t("Surprise me"),
    onclick: async () => {
      if (!state.movies.length) return toast(t("Add some movies first."));
      const chosen = await surpriseSheet(randomMovie);
      if (chosen) { ui.scroll = scroller.scrollTop; go(`/movie/${encodeURIComponent(chosen.Title)}`); }
    } }, "🎲");

  const sortLabel = () => SORTS.find(([value]) => value === ui.sort)[1];
  const updateSortLabel = () => { sortButton.textContent = `↕ ${sortLabel()}`; };
  updateSortLabel();

  // your own lists: one chip per tag, only when at least one movie has a tag
  const tagRow = h("div", { class: "tag-row" });
  function drawTags() {
    const tags = allTags(state.movies);
    if (ui.tag && !tags.some(([tag]) => tag.toLowerCase() === ui.tag.toLowerCase())) ui.tag = "";
    tagRow.hidden = !tags.length;
    tagRow.replaceChildren(chips([["", t("All lists")], ...tags.map(([tag, count]) => [tag, `${tag} (${count})`])], ui.tag || "", (value) => { ui.tag = value; draw(); }));
  }
  drawTags();

  const top = h("header", { class: "topbar" },
    h("div", { class: "brand" },
      h("div", { class: "brand-badge", "aria-hidden": "true" }, "🎬"),
      h("div", { class: "brand-text" }, h("strong", {}, "Movie Tracker"), subtitle)
    ),
    h("label", { class: "search" }, h("span", { "aria-hidden": "true" }, "🔍"), search, clear),
    h("div", { class: "filter-row" }, filterChips, sortButton, diceButton),
    tagRow
  );

  // ---- the grid
  function card(movie) {
    const favorite = h("button", {
      type: "button", class: `heart ${movie.Favorite ? "on" : ""}`.trim(),
      "aria-label": movie.Favorite ? t("Remove from favorites") : t("Add to favorites"),
      onclick: async (event) => {
        event.stopPropagation();
        const on = await toggleFavorite(movie.Title);
        favorite.classList.toggle("on", on);
        favorite.textContent = on ? "♥" : "♡";
        favorite.setAttribute("aria-label", on ? t("Remove from favorites") : t("Add to favorites"));
        if (ui.filter !== "All") draw();
      },
    }, movie.Favorite ? "♥" : "♡");

    const genre = String(movie.Genre || "").split(",")[0].trim();
    const sub = [movie.Year, t(genre)].filter(Boolean).join(" • ");

    const open = () => { ui.scroll = scroller.scrollTop; go(`/movie/${encodeURIComponent(movie.Title)}`); };

    return h("article", { role: "listitem" },
      h("div", { class: "card", tabindex: "0", role: "button", "aria-label": t("Open {title}", { title: movie.Title }),
        onclick: open, onkeydown: (event) => { if (event.key === "Enter") open(); } },
        poster(movie),
        favorite,
        h("div", { class: "card-body" },
          h("div", { class: "card-title", dir: "auto" }, movie.Title),
          h("div", { class: "card-sub", dir: "auto" }, sub || " "),
          h("div", { class: "card-pills" },
            movie.IMDB ? h("span", { class: "pill" }, `IMDB ${movie.IMDB}`) : null,
            movie.status ? h("span", { class: "pill status" }, t(movie.status)) : null
          )
        )
      )
    );
  }

  function draw() {
    const shown = view(state.movies, ui);
    const watched = state.movies.filter((m) => m.status === "Saw").length;
    const count = state.movies.length;
    subtitle.textContent = t(count === 1 ? "{count} title  •  {watched} watched" : "{count} titles  •  {watched} watched", { count, watched });

    grid.replaceChildren(...shown.map(card));
    grid.hidden = shown.length === 0;
    emptyBox.hidden = shown.length !== 0;

    if (!state.movies.length) {
      emptyBox.replaceChildren(
        h("div", { class: "big", "aria-hidden": "true" }, "🎬"),
        h("strong", {}, t("Your library is empty")),
        t("Tap + to add your first movie or series.")
      );
    } else if (!shown.length) {
      emptyBox.replaceChildren(
        h("div", { class: "big", "aria-hidden": "true" }, "🔎"),
        h("strong", {}, t("Nothing matches")),
        t("Try a different search or filter.")
      );
    }
  }

  scroller.addEventListener("scroll", () => { ui.scroll = scroller.scrollTop; }, { passive: true });

  const fab = h("button", { type: "button", class: "fab", "aria-label": t("Add a movie"), onclick: () => go("/add") }, "+");

  draw();
  tabShell(root, "library", [top, scroller, fab]);

  // come back to the same place after opening a movie
  requestAnimationFrame(() => { scroller.scrollTop = ui.scroll || 0; });
}

