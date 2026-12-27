// Navigation helpers and the bottom tab bar.
import { h } from "./util.js";
import { t, isRtl } from "./i18n.js";

export function go(path) {
  location.hash = `#${path}`;
}

/** Go to a screen without leaving the current one in the back history. */
export function replace(path) {
  location.replace(`#${path}`);
}

export function back() {
  if (history.length > 1) history.back();
  else replace("/");
}

const TABS = [
  ["library", "/", "🎬", t("Library")],
  ["stats", "/stats", "📊", t("Stats")],
  ["settings", "/settings", "👤", t("Profile")],
];

/** A main screen with the bottom tab bar. `content` is a list of elements. */
export function tabShell(root, active, content) {
  const nav = h("nav", { class: "nav", "aria-label": t("Main") },
    TABS.map(([id, path, icon, label]) =>
      h("a", { href: `#${path}`, class: id === active ? "on" : "", "aria-current": id === active ? "page" : null },
        h("span", { class: "icon", "aria-hidden": "true" }, icon), label)
    )
  );

  root.replaceChildren(h("main", { class: "screen" }, ...content, nav));
}

/** A secondary screen with a back arrow and a title (no tab bar). */
export function pageShell(root, title, content, { actions = [] } = {}) {
  const bar = h("header", { class: "pagebar" },
    h("button", { type: "button", class: "icon-btn", "aria-label": t("Back"), onclick: back }, isRtl() ? "→" : "←"),
    h("h1", {}, title),
    ...actions
  );

  root.replaceChildren(h("main", { class: "screen" }, bar, ...content));
}
