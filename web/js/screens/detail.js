// One movie: poster, ratings, facts, and where to watch it.
import { h, watchLinks } from "../util.js";
import { poster, starsText, confirmDialog, toast } from "../ui.js";
import { TYPE_LABELS } from "../movies.js";
import { findMovie, removeMovie, toggleFavorite } from "../state.js";
import { pageShell, go, replace } from "../shell.js";

const shown = (value) => {
  const text = String(value ?? "").trim();
  return text && text !== "N/A" ? text : "—";
};

export function renderDetail(root, title) {
  const movie = findMovie(title);

  if (!movie) {
    toast("That movie is no longer in your library.");
    replace("/");
    return;
  }

  const rotten = shown(movie["Rotten Tomatoes"]);
  const personal = parseFloat(movie["Personal Rating"]) || 0;
  const points = Math.max(0, Math.min(10, Math.round(personal)));

  const heart = h("button", {
    type: "button", class: "icon-btn", "aria-label": movie.Favorite ? "Remove from favorites" : "Add to favorites",
    onclick: async () => {
      const on = await toggleFavorite(movie.Title);
      heart.textContent = on ? "❤️" : "♡";
      heart.setAttribute("aria-label", on ? "Remove from favorites" : "Add to favorites");
    },
  }, movie.Favorite ? "❤️" : "♡");

  const genres = String(movie.Genre || "").split(",").map((g) => g.trim()).filter(Boolean);
  const subtitle = [shown(movie.Year) === "—" ? "" : movie.Year, TYPE_LABELS[movie.Movie_type] || movie.Movie_type,
    shown(movie.Runtime) === "—" ? "" : movie.Runtime].filter(Boolean).join("  •  ");

  const facts = [["Director", shown(movie.Director)]];
  if (movie.Movie_type === "series") {
    facts.push(["Season", shown(movie.season)], ["Episode", shown(movie.episode)]);
  }

  const content = h("div", { class: "scroll" },
    h("div", { class: "page" },
      h("div", { class: "detail-hero" },
        poster(movie),
        h("div", { class: "detail-main" },
          h("h2", { dir: "auto" }, movie.Title),
          h("div", { class: "sub" }, subtitle),
          h("div", { class: "tags" },
            genres.map((g) => h("span", { class: "tag" }, g)),
            movie.status ? h("span", { class: `tag status-${movie.status}` }, movie.status) : null
          )
        )
      ),

      h("div", { class: "tiles" },
        h("div", { class: "tile imdb" }, h("b", {}, shown(movie.IMDB)), h("small", {}, "IMDb")),
        h("div", { class: "tile rotten" }, h("b", {}, rotten === "—" ? rotten : `${rotten.replace("%", "")}%`), h("small", {}, "🍅 Rotten Tomatoes")),
        h("div", { class: "tile mine" },
          h("b", {}, personal > 0 ? personal.toFixed(1) : "—"),
          h("small", {}, personal > 0 ? starsText(points) : "Not rated yet"))
      ),

      h("dl", { class: "facts" }, facts.map(([name, value]) => [h("dt", {}, name), h("dd", {}, value)])),

      h("div", { class: "section-title" }, "WATCH ON"),
      h("div", { class: "watch" },
        watchLinks(movie.Title).map((link) =>
          h("a", { href: link.href, target: "_blank", rel: "noopener noreferrer", style: { "--service": link.color } }, `▶  ${link.name}`)
        )
      ),

      h("div", { class: "action-row" },
        h("button", { type: "button", class: "btn danger", onclick: async () => {
          const sure = await confirmDialog("Delete movie", `Are you sure you want to delete '${movie.Title}'?`, { confirmText: "Delete", danger: true });
          if (!sure) return;
          await removeMovie(movie.Title);
          toast("Deleted");
          replace("/");
        } }, "Delete"),
        h("button", { type: "button", class: "btn primary", onclick: () => go(`/edit/${encodeURIComponent(movie.Title)}`) }, "Edit")
      )
    )
  );

  pageShell(root, "Movie", [content], { actions: [heart] });
}

