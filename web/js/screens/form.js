// Add a movie, or edit one. One form for both.
import { h, todayISO } from "../util.js";
import { t } from "../i18n.js";
import { poster, chips, starRating, toast, chooseMatch } from "../ui.js";
import { STATUS_LABELS, STATUSES, TYPE_LABELS, emptyMovie, movieFromOmdb, normalize } from "../movies.js";
import { addMovie, findMovie, updateMovie } from "../state.js";
import { searchTitles, lookupById, LOOKUP_MESSAGES, downloadPoster, imageToDataUrl } from "../omdb.js";
import { settings } from "../store.js";
import { pageShell, go, replace } from "../shell.js";

export function renderForm(root, mode, title) {
  const editing = mode === "edit";
  const original = editing ? findMovie(title) : null;

  if (editing && !original) {
    toast(t("That movie is no longer in your library."));
    replace("/");
    return;
  }

  const draft = editing ? normalize(original) : emptyMovie();

  // ---------------------------------------------------------------- fields
  const text = (key, label, options = {}) => {
    const input = h("input", {
      class: "input", value: draft[key] ?? "", autocomplete: "off", "aria-label": label, dir: "auto",
      inputmode: options.numeric ? "decimal" : null,
      type: options.date ? "date" : null,
      autocapitalize: options.words ? "words" : null,
    });
    return { input, field: h("label", { class: "field" }, h("span", {}, label), input) };
  };

  const titleField = text("Title", t("Title *"), { words: true });
  const yearField = text("Year", t("Year"), { numeric: true });
  const runtimeField = text("Runtime", t("Runtime (e.g. 120)"), { numeric: true });
  const genreField = text("Genre", t("Genre (separate with commas)"), { words: true });
  const directorField = text("Director", t("Director"), { words: true });
  const tagsField = text("Tags", t("Tags (separate with commas)"), { words: true });
  const watchedField = text("Watched", t("Watched on"), { date: true });
  const imdbField = text("IMDB", t("IMDb (0 - 10)"), { numeric: true });
  const rottenField = text("Rotten Tomatoes", t("Rotten Tomatoes (0 - 100)"), { numeric: true });
  const seasonField = text("season", t("Season"), { numeric: true });
  const episodeField = text("episode", t("Episode"), { numeric: true });

  const seriesBox = h("div", { class: "field-row" }, seasonField.field, episodeField.field);
  const typeChips = chips(
    Object.entries(TYPE_LABELS), draft.Movie_type,
    (value) => { draft.Movie_type = value; seriesBox.hidden = value !== "series"; }
  );
  seriesBox.hidden = draft.Movie_type !== "series";

  const statusChips = chips(STATUSES.map((s) => [s, STATUS_LABELS[s]]), draft.status, (value) => { draft.status = value; });

  // personal rating: half stars plus an exact number box that stay in step
  const ratingBox = h("input", { class: "input", inputmode: "decimal", "aria-label": t("Rating number"), value: draft["Personal Rating"] });
  const stars = starRating(parseFloat(draft["Personal Rating"]) || 0, (points) => { ratingBox.value = points.toFixed(1); });
  ratingBox.addEventListener("input", () => {
    const number = parseFloat(String(ratingBox.value).replace(",", "."));
    stars.value = Number.isFinite(number) ? number : 0;
  });

  const favorite = h("button", { type: "button", class: "btn toggle-heart", onclick: () => { draft.Favorite = !draft.Favorite; drawFavorite(); } });
  const drawFavorite = () => {
    favorite.textContent = draft.Favorite ? t("❤️  Favorite") : t("♡  Add to favorites");
    favorite.classList.toggle("primary", draft.Favorite);
  };
  drawFavorite();

  // ---------------------------------------------------------------- poster
  const posterSlot = h("div", { class: "poster-slot" });
  const drawPoster = () => posterSlot.replaceChildren(poster({ Poster: draft.Poster, Title: titleField.input.value || "movie" }));
  drawPoster();

  const photo = h("input", { type: "file", accept: "image/*", hidden: true });
  photo.addEventListener("change", async () => {
    const file = photo.files && photo.files[0];
    if (!file) return;
    try {
      draft.Poster = await imageToDataUrl(file);
      drawPoster();
    } catch {
      showError(t("That picture could not be read."));
    }
    photo.value = "";
  });

  const removePoster = h("button", { type: "button", class: "btn", onclick: () => { draft.Poster = ""; drawPoster(); } }, t("Remove poster"));

  const fillButton = h("button", { type: "button", class: "btn primary", onclick: () => fill() }, t("🔍  Fill from OMDb"));
  let busy = false;

  async function fill() {
    if (busy) return;

    const name = titleField.input.value.trim();
    if (!name) return showError(t("Type a title first, then press Fill from OMDb."));

    showError("");
    busy = true;
    fillButton.textContent = t("Searching...");

    try {
      const key = settings.omdbKey;
      const search = await searchTitles(name, key, 1);

      if (search.status !== "ok") return showError(LOOKUP_MESSAGES[search.status] || LOOKUP_MESSAGES.error);

      // One match: use it. Several: let the person see the posters and choose.
      let match = search.results[0];

      if (search.results.length > 1) {
        fillButton.textContent = t("Choose one...");
        match = await chooseMatch({
          name,
          first: search,
          loadMore: async (page) => {
            const more = await searchTitles(name, key, page);
            return more.status === "ok" ? more : null;
          },
          isTaken: (title) => !!findMovie(title),
        });

        if (!match) return;   // cancelled: leave the form alone
      }

      fillButton.textContent = t("Loading...");
      const details = await lookupById(match.imdbID, key);

      if (details.status !== "ok") return showError(LOOKUP_MESSAGES[details.status] || LOOKUP_MESSAGES.error);

      const found = movieFromOmdb(details.data);

      // Titles are unique in the library. If this one is taken, add the year so
      // both can be kept: "Alien" and "Alien (2023)".
      const original = found.Title;
      const renamed = !!found.Year && !!findMovie(found.Title);
      if (renamed) found.Title = `${found.Title} (${found.Year})`;

      titleField.input.value = found.Title;
      yearField.input.value = found.Year;
      runtimeField.input.value = found.Runtime;
      genreField.input.value = found.Genre;
      directorField.input.value = found.Director;
      imdbField.input.value = found.IMDB;
      rottenField.input.value = found["Rotten Tomatoes"];
      typeChips.value = found.Movie_type;
      draft.Movie_type = found.Movie_type;
      seriesBox.hidden = found.Movie_type !== "series";

      // keep the poster on the phone; if the download fails, keep the web address
      fillButton.textContent = t("Saving poster...");
      draft.Poster = (await downloadPoster(found.Poster)) || found.Poster;
      drawPoster();

      if (renamed) showError(t("'{title}' is already in your collection, so the year was added to the title.", { title: original }));
    } finally {
      busy = false;
      fillButton.textContent = t("🔍  Fill from OMDb");
    }
  }

  // ---------------------------------------------------------------- save
  const error = h("p", { class: "error", role: "alert" });
  function showError(message) { error.textContent = message; }

  async function save() {
    showError("");

    const movie = {
      ...draft,
      Title: titleField.input.value,
      Year: yearField.input.value,
      Runtime: runtimeField.input.value,
      Genre: genreField.input.value,
      Director: directorField.input.value,
      IMDB: imdbField.input.value,
      "Rotten Tomatoes": rottenField.input.value,
      "Personal Rating": ratingBox.value,
      season: seasonField.input.value,
      episode: episodeField.input.value,
      Tags: tagsField.input.value,
      Watched: watchedField.input.value,
    };

    // Marking a movie as seen records the day, unless you already picked one.
    if (movie.status === "Saw" && original?.status !== "Saw" && !String(movie.Watched).trim()) movie.Watched = todayISO();

    saveButton.disabled = true;
    try {
      const problem = editing ? await updateMovie(original.Title, movie) : await addMovie(movie);
      if (problem) return showError(problem);

      toast(editing ? t("Saved") : t("Added to your library"));
      replace(editing ? `/movie/${encodeURIComponent(movie.Title.trim())}` : "/");
    } finally {
      saveButton.disabled = false;
    }
  }

  const saveButton = h("button", { type: "button", class: "btn primary", onclick: save }, editing ? t("✓ Save changes") : t("✓ Add movie"));

  const body = h("div", { class: "scroll" },
    h("div", { class: "page" },
      h("div", { class: "form-poster" },
        posterSlot,
        h("div", { class: "form-poster-actions" },
          editing ? null : fillButton,
          editing ? null : h("p", { class: "hint" }, t("Looks up the details and saves the poster.")),
          h("button", { type: "button", class: "btn", onclick: () => photo.click() }, t("🖼  Choose photo")),
          removePoster,
          photo
        )
      ),

      titleField.field,
      h("div", { class: "field" }, h("span", {}, t("Type")), typeChips),
      h("div", { class: "field-row" }, yearField.field, runtimeField.field),
      genreField.field,
      directorField.field,
      tagsField.field,
      seriesBox,

      h("div", { class: "section-title" }, t("RATINGS")),
      h("div", { class: "field-row" }, imdbField.field, rottenField.field),
      h("div", { class: "field" }, h("span", {}, t("Your rating")), h("div", { class: "rating-row" }, stars, ratingBox)),

      h("div", { class: "section-title" }, t("STATUS")),
      statusChips,
      watchedField.field,
      h("div", { style: { height: "16px" } }),
      favorite
    )
  );

  const footer = h("div", { class: "form-footer" },
    error,
    h("button", { type: "button", class: "btn", onclick: () => history.length > 1 ? history.back() : go("/") }, t("Cancel")),
    saveButton
  );

  pageShell(root, editing ? t("Edit — {title}", { title: original.Title }) : t("Add Movie"), [body, footer]);

  if (!editing) titleField.input.focus();
}
