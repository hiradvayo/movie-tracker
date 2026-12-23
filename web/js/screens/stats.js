// Counts and averages for the whole library.
import { h } from "../util.js";
import { STATUSES, STATUS_LABELS, stats } from "../movies.js";
import { state } from "../state.js";
import { tabShell } from "../shell.js";

export function renderStats(root) {
  const s = stats(state.movies);
  const number = (value, digits) => (value === null ? "—" : value.toFixed(digits));

  const bar = (label, count, total) =>
    h("div", { class: "bar-row" },
      h("span", {}, label),
      h("div", { class: "bar", role: "img", "aria-label": `${label}: ${count} of ${total}` },
        h("i", { style: { width: total ? `${Math.round((count / total) * 100)}%` : "0%" } })),
      h("b", {}, count)
    );

  const content = h("div", { class: "scroll" },
    h("div", { class: "page" },
      h("div", { class: "stat-hero" },
        h("div", { class: "tile" }, h("b", { style: { color: "var(--accent)" } }, s.total), h("small", {}, "Total titles")),
        h("div", { class: "tile imdb" }, h("b", {}, `⭐ ${number(s.avgImdb, 1)}`), h("small", {}, "Average IMDb"))
      ),
      h("div", { class: "stat-hero", style: { marginTop: "12px" } },
        h("div", { class: "tile mine" }, h("b", {}, number(s.avgPersonal, 1)), h("small", {}, "Your average rating")),
        h("div", { class: "tile" }, h("b", {}, `❤️ ${s.favorites}`), h("small", {}, "Favorites"))
      ),

      h("div", { class: "section-title" }, "BY TYPE"),
      h("div", { class: "bars" },
        bar("🎬 Movies", s.movie, s.total),
        bar("📺 Series", s.series, s.total),
        bar("🗂 Other", s.other, s.total)
      ),

      h("div", { class: "section-title" }, "BY STATUS"),
      h("div", { class: "bars" }, STATUSES.map((status) => bar(STATUS_LABELS[status], s.byStatus[status], s.total)))
    )
  );

  tabShell(root, "stats", [
    h("header", { class: "pagebar", style: { paddingLeft: "16px" } }, h("h1", {}, "📊  Statistics")),
    content,
  ]);
}
