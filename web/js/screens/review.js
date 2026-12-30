// Year in review: what you watched in one year, and a picture of it to keep or share.
import { h } from "../util.js";
import { t, getLang, isRtl } from "../i18n.js";
import { review, reviewYears } from "../movies.js";
import { state } from "../state.js";
import { pageShell } from "../shell.js";
import { chips, toast } from "../ui.js";

// Dates are stored in the ordinary (Gregorian) calendar, so the months are its months in both languages.
const monthName = (index, style) =>
  new Intl.DateTimeFormat(getLang() === "fa" ? "fa-IR-u-ca-gregory-nu-latn" : "en", { month: style })
    .format(new Date(2001, index, 15));

let chosen = "";

export function renderReview(root) {
  const years = reviewYears(state.movies);

  if (!years.length) {
    pageShell(root, t("Year in review"), [h("div", { class: "scroll" }, h("div", { class: "page" },
      h("div", { class: "empty" },
        h("p", {}, t("Nothing to review yet.")),
        h("p", {}, t("Mark a movie as Saw and it gets today's date. You can change the date on the edit screen."))
      )))]);
    return;
  }

  if (!years.includes(chosen)) chosen = years[0];
  const year = chosen;
  const data = review(state.movies, year);
  const most = Math.max(...data.months, 1);

  const tile = (value, label) => h("div", { class: "tile" }, h("b", {}, value), h("small", {}, label));
  const section = (title, ...body) => [h("div", { class: "section-title" }, title), ...body];

  pageShell(root, t("Year in review"), [h("div", { class: "scroll" }, h("div", { class: "page" },
    chips(years.map((y) => [y, y]), year, (value) => { chosen = value; renderReview(root); }),

    h("div", { class: "review-hero" },
      h("b", {}, data.total),
      h("span", {}, t("titles watched in {year}", { year }))),

    h("div", { class: "stat-hero" },
      tile(data.films, t("Movies")),
      tile(data.series, t("Series")),
      tile(data.hours, t("Hours of movies")),
      tile(data.average === null ? "—" : data.average.toFixed(1), t("Your average rating"))),

    data.top.length ? section(t("YOUR TOP RATED"), h("ol", { class: "review-list" },
      data.top.map((m) => h("li", {}, h("bdi", {}, m.Title), h("b", {}, `★ ${Number(m["Personal Rating"]).toFixed(1)}`))))) : null,

    data.genres.length ? section(t("FAVOURITE GENRES"), h("ul", { class: "review-list" },
      data.genres.map(([genre, count]) => h("li", {}, h("span", {}, t(genre)), h("b", {}, count))))) : null,

    section(t("MONTH BY MONTH"), h("div", { class: "bars" }, data.months.map((count, index) =>
      h("div", { class: "bar-row" },
        h("span", {}, monthName(index, "long")),
        h("div", { class: "bar", role: "img", "aria-label": `${monthName(index, "long")}: ${count}` },
          h("i", { style: { width: `${Math.round((count / most) * 100)}%` } })),
        h("b", {}, count))))),

    h("button", { type: "button", class: "btn primary block review-save", onclick: () => savePicture(year, data) },
      t("🖼 Save as picture"))
  ))]);
}

/** Draw the summary as a 1080 x 1350 picture (the shape social apps like). */
export function drawPicture(year, data) {
  const canvas = document.createElement("canvas");
  canvas.width = 1080;
  canvas.height = 1350;
  const ctx = canvas.getContext("2d");
  const rtl = isRtl();
  ctx.direction = rtl ? "rtl" : "ltr";

  const font = (size, weight = 400) => { ctx.font = `${weight} ${size}px system-ui, "Segoe UI", Tahoma, sans-serif`; };
  const write = (text, x, y, { size = 40, weight = 400, color = "#f4f2ff", align = "center", width = 920 } = {}) => {
    font(size, weight);
    ctx.fillStyle = color;
    ctx.textAlign = align;
    let shown = String(text);
    while (ctx.measureText(shown).width > width && shown.length > 2) shown = `${shown.slice(0, -2)}…`;
    ctx.fillText(shown, x, y);
  };
  const start = rtl ? 990 : 90;       // the side a line begins on
  const end = rtl ? 90 : 990;

  const background = ctx.createLinearGradient(0, 0, 1080, 1350);
  background.addColorStop(0, "#1b1340");
  background.addColorStop(1, "#0b0b12");
  ctx.fillStyle = background;
  ctx.fillRect(0, 0, 1080, 1350);

  write(t("🎬 Movie Tracker"), 540, 110, { size: 38, color: "#b9b4d6" });
  write(t("My {year} in movies", { year }), 540, 200, { size: 66, weight: 700 });
  write(data.total, 540, 430, { size: 210, weight: 800, color: "#a78bfa" });
  write(t("titles watched in {year}", { year }), 540, 500, { size: 40 });

  const figures = [
    [data.films, t("Movies")],
    [data.series, t("Series")],
    [data.hours, t("Hours of movies")],
    [data.average === null ? "—" : data.average.toFixed(1), t("Your average rating")],
  ];
  figures.forEach(([value, label], index) => {
    const x = 150 + (rtl ? 3 - index : index) * 260;
    write(value, x, 630, { size: 64, weight: 700, color: "#f9a8d4" });
    write(label, x, 682, { size: 26, color: "#b9b4d6", width: 240 });
  });

  let y = 800;
  if (data.top.length) {
    write(t("YOUR TOP RATED"), start, y, { size: 30, weight: 700, color: "#a78bfa", align: "start" });
    for (const movie of data.top) {
      y += 66;
      write(movie.Title, start, y, { size: 42, align: "start", width: 720 });
      write(`★ ${Number(movie["Personal Rating"]).toFixed(1)}`, end, y, { size: 36, color: "#fbbf24", align: "end" });
    }
    y += 100;
  }
  if (data.genres.length) {
    write(t("FAVOURITE GENRES"), start, y, { size: 30, weight: 700, color: "#a78bfa", align: "start" });
    write(data.genres.map(([genre]) => t(genre)).join(getLang() === "fa" ? "، " : ", "), start, y + 62, { size: 42, align: "start" });
  }

  const most = Math.max(...data.months, 1);
  data.months.forEach((count, index) => {
    const x = 90 + (rtl ? 11 - index : index) * 77;
    const height = Math.round((count / most) * 110);
    ctx.fillStyle = count ? "#8b5cf6" : "#2a2547";
    ctx.fillRect(x, 1280 - Math.max(height, 6), 53, Math.max(height, 6));
    write(getLang() === "fa" ? index + 1 : monthName(index, "narrow"), x + 26, 1318, { size: 24, color: "#b9b4d6" });
  });

  return canvas;
}

async function savePicture(year, data) {
  const name = `movie-tracker-${year}.png`;
  const canvas = drawPicture(year, data);

  if (window.AndroidBridge && typeof window.AndroidBridge.saveBase64 === "function") {
    window.AndroidBridge.saveBase64(name, "image/png", canvas.toDataURL("image/png").split(",")[1]);
    return;
  }

  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!blob) return toast(t("Could not make the picture."));

  // phones (mainly iPhone) get the share sheet, which includes "Save image"
  const file = new File([blob], name, { type: "image/png" });
  if (navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file] });
      return;
    } catch (error) {
      if (error.name === "AbortError") return;     // closed the share sheet on purpose
    }
  }

  const url = URL.createObjectURL(blob);
  const link = h("a", { href: url, download: name });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
