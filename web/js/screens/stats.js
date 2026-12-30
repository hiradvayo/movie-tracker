// Counts and averages for the whole library.
import { h } from "../util.js";
import { t } from "../i18n.js";
import { STATUSES, STATUS_LABELS, stats } from "../movies.js";
import { state } from "../state.js";
import { go, tabShell } from "../shell.js";

export function renderStats(root) {
  const s = stats(state.movies);
  const number = (value, digits) => (value === null ? "—" : value.toFixed(digits));

  const bar = (label, count, total) =>
    h("div", { class: "bar-row" },
      h("span", {}, label),
      h("div", { class: "bar", role: "img", "aria-label": t("{label}: {count} of {total}", { label, count, total }) },
        h("i", { style: { width: total ? `${Math.round((count / total) * 100)}%` : "0%" } })),
      h("b", {}, count)
    );

  const content = h("div", { class: "scroll" },
    h("div", { class: "page" },
      h("button", { type: "button", class: "btn primary block", style: { marginBottom: "14px" }, onclick: () => go("/review") },
        t("✨ Year in review")),
      h("div", { class: "stat-hero" },
        h("div", { class: "tile" }, h("b", { style: { color: "var(--accent)" } }, s.total), h("small", {}, t("Total titles"))),
        h("div", { class: "tile imdb" }, h("b", {}, `⭐ ${number(s.avgImdb, 1)}`), h("small", {}, t("Average IMDb")))
      ),
      h("div", { class: "stat-hero", style: { marginTop: "12px" } },
        h("div", { class: "tile mine" }, h("b", {}, number(s.avgPersonal, 1)), h("small", {}, t("Your average rating"))),
        h("div", { class: "tile" }, h("b", {}, `❤️ ${s.favorites}`), h("small", {}, t("Favorites")))
      ),

      h("div", { class: "section-title" }, t("BY TYPE")),
      h("div", { class: "bars" },
        bar(t("🎬 Movies"), s.movie, s.total),
        bar(t("📺 Series"), s.series, s.total),
        bar(t("🗂 Other"), s.other, s.total)
      ),

      h("div", { class: "section-title" }, t("BY STATUS")),
      h("div", { class: "bars" }, STATUSES.map((status) => bar(STATUS_LABELS[status], s.byStatus[status], s.total)))
    )
  );

  tabShell(root, "stats", [
    h("header", { class: "pagebar", style: { paddingInlineStart: "16px" } }, h("h1", {}, t("📊  Statistics"))),
    content,
  ]);
}
