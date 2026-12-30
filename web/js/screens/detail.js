// One movie: poster, ratings, facts, and where to watch it.
import { h, watchLinks } from "../util.js";
import { t } from "../i18n.js";
import { poster, starsText, confirmDialog, toast } from "../ui.js";
import { TYPE_LABELS, STATUS_LABELS, tagList } from "../movies.js";
import { state, findMovie, removeMovie, toggleFavorite } from "../state.js";
import { pageShell, go, replace } from "../shell.js";

const shown = (value) => {
  const text = String(value ?? "").trim();
  return text && text !== "N/A" ? text : "—";
};

export function renderDetail(root, title) {
  const movie = findMovie(title);

  if (!movie) {
    toast(t("That movie is no longer in your library."));
    replace("/");
    return;
  }

  const rotten = shown(movie["Rotten Tomatoes"]);
  const personal = parseFloat(movie["Personal Rating"]) || 0;
  const points = Math.max(0, Math.min(10, Math.round(personal)));

  const heart = h("button", {
    type: "button", class: "icon-btn", "aria-label": movie.Favorite ? t("Remove from favorites") : t("Add to favorites"),
    onclick: async () => {
      const on = await toggleFavorite(movie.Title);
      heart.textContent = on ? "❤️" : "♡";
      heart.setAttribute("aria-label", on ? t("Remove from favorites") : t("Add to favorites"));
    },
  }, movie.Favorite ? "❤️" : "♡");

  const genres = String(movie.Genre || "").split(",").map((g) => g.trim()).filter(Boolean);
  const subtitle = [shown(movie.Year) === "—" ? "" : movie.Year, TYPE_LABELS[movie.Movie_type] || movie.Movie_type,
    shown(movie.Runtime) === "—" ? "" : String(movie.Runtime).replace(/\bmin\b/, t("min"))].filter(Boolean).join("  •  ");

  const facts = [[t("Director"), shown(movie.Director)]];
  if (movie.Movie_type === "series") {
    facts.push([t("Season"), shown(movie.season)], [t("Episode"), shown(movie.episode)]);
  }

  if (movie.Watched) facts.push([t("Watched on"), movie.Watched]);

  const content = h("div", { class: "scroll" },
    h("div", { class: "page" },
      h("div", { class: "detail-hero" },
        poster(movie),
        h("div", { class: "detail-main" },
          h("h2", { dir: "auto" }, movie.Title),
          h("div", { class: "sub" }, subtitle),
          h("div", { class: "tags" },
            genres.map((g) => h("span", { class: "tag" }, t(g))),
            tagList(movie).map((tag) => h("button", { type: "button", class: "tag list", onclick: () => { state.ui.tag = tag; go("/"); } }, "🏷 " + tag)),
            movie.status ? h("span", { class: `tag status-${movie.status}` }, t(movie.status)) : null
          )
        )
      ),

      h("div", { class: "tiles" },
        h("div", { class: "tile imdb" }, h("b", {}, shown(movie.IMDB)), h("small", {}, t("IMDb"))),
        h("div", { class: "tile rotten" }, h("b", {}, rotten === "—" ? rotten : `${rotten.replace("%", "")}%`), h("small", {}, t("🍅 Rotten Tomatoes"))),
        h("div", { class: "tile mine" },
          h("b", {}, personal > 0 ? personal.toFixed(1) : "—"),
          h("small", {}, personal > 0 ? starsText(points) : t("Not rated yet")))
      ),

      h("dl", { class: "facts" }, facts.map(([name, value]) => [h("dt", {}, name), h("dd", {}, value)])),

      h("div", { class: "section-title" }, t("WATCH ON")),
      h("div", { class: "watch" },
        watchLinks(movie.Title).map((link) =>
          h("a", { href: link.href, target: "_blank", rel: "noopener noreferrer", style: { "--service": link.color } }, `▶  ${link.name}`)
        )
      ),

      h("div", { class: "action-row" },
        h("button", { type: "button", class: "btn danger", onclick: async () => {
          const sure = await confirmDialog(t("Delete movie"), t("Are you sure you want to delete '{title}'?", { title: movie.Title }), { confirmText: t("Delete"), danger: true });
          if (!sure) return;
          await removeMovie(movie.Title);
          toast(t("Deleted"));
          replace("/");
        } }, t("Delete")),
        h("button", { type: "button", class: "btn primary", onclick: () => go(`/edit/${encodeURIComponent(movie.Title)}`) }, t("Edit"))
      )
    )
  );

  pageShell(root, t("Movie"), [content], { actions: [heart] });
}

