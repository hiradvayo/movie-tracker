// Small helpers shared by the whole app.

/**
 * Build a DOM element: h("button", {class: "btn", onclick: fn}, "Save").
 * Text is always added as text (never as HTML), so movie titles and other
 * typed values can never inject markup.
 */
export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);

  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;

    if (key === "class") {
      el.className = value;
    } else if (key === "style" && typeof value === "object") {
      Object.assign(el.style, value);
    } else if (key.startsWith("on") && typeof value === "function") {
      el.addEventListener(key.slice(2).toLowerCase(), value);
    } else if (key === "value" || key === "checked" || key === "disabled" || key === "selected") {
      el[key] = value;
    } else {
      el.setAttribute(key, value === true ? "" : value);
    }
  }

  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child.nodeType ? child : document.createTextNode(String(child)));
  }

  return el;
}

/** The first number found in a value: "8.5", "N/A", "" and "2015–2019" all work. */
export function sortNumber(value) {
  const match = String(value ?? "").match(/\d+(\.\d+)?/);
  return match ? parseFloat(match[0]) : 0;
}

/** Turn Persian and Arabic-Indic digits into 0-9, and "," or "٫" into ".". */
export function normalizeDigits(text) {
  return String(text ?? "")
    .replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - 0x06f0))
    .replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x0660))
    .replace(/[٫,]/g, ".");
}

export const WATCH_SERVICES = [
  { name: "Namava", url: "https://www.namava.ir/search?query={}", color: "#F97316" },
  { name: "Filimo", url: "https://www.filimo.com/search/{}", color: "#EAB308" },
  // Netflix is paused for now. To bring it back, add this line to the list:
  //   { name: "Netflix", url: "https://www.netflix.com/search?q={}", color: "#E50914" },
];

/** Search-page addresses for a title on each streaming service. */
export function watchLinks(title) {
  const query = encodeURIComponent(String(title ?? "").trim());
  return WATCH_SERVICES.map((service) => ({
    ...service,
    href: service.url.replace("{}", () => query),
  }));
}

export function debounce(fn, wait = 150) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

const AVATAR_COLORS = ["#8B5CF6", "#EC4899", "#3B82F6", "#10B981", "#F59E0B", "#EF4444"];

/** The same name always gets the same color. */
export function avatarColor(name) {
  let sum = 0;
  for (const ch of String(name).toLowerCase()) sum += ch.codePointAt(0);
  return AVATAR_COLORS[sum % AVATAR_COLORS.length];
}

export function initial(name) {
  return (String(name).trim()[0] || "?").toUpperCase();
}

/** "2026-12-22T03:40:00" -> "2026-12-22" */
export function dateOnly(iso) {
  return iso ? String(iso).slice(0, 10) : "";
}

/** Today as "2026-12-31" (the phone's own date, not UTC). */
export function todayISO() {
  const now = new Date();
  const two = (n) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}
