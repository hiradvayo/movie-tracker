// A guide to the whole app, in English and Persian. It can be opened without
// signing in (from the login screen), and either language can be read at any time.
import { h } from "../util.js";
import { t, getLang } from "../i18n.js";
import { chips } from "../ui.js";
import { pageShell } from "../shell.js";
import { showTour } from "../tour.js";

// Each section: [heading, [paragraphs or "- list item" lines]].
const GUIDE = {
  en: [
    ["What is Movie Tracker?", [
      "A place to keep every movie and series you have watched, want to watch, or dropped: with posters, ratings and where to stream them.",
      "It works on the web (any phone or computer), as an Android app, and as a PC app. The phone app works offline.",
    ]],
    ["Getting started", [
      "- If you see Sign in / Create an account: use your email and a password (at least 6 characters). Your movies are saved to your account, so they are the same on every device you sign in on.",
      "- If you see profiles instead: create a profile with a name and a password. Those movies stay on this device only.",
      "- You stay signed in until you press Log out on the Profile screen.",
    ]],
    ["Adding a movie", [
      "- Tap the + button, type the title, then press Fill from OMDb.",
      "- Many movies share a name, so you get a list with posters, years and types. Tap the right one. Use Show more results if yours is not there yet.",
      "- If you already have a movie with that name, the year is added to the title, for example Alien (2023), so both can be kept.",
      "- You can also fill everything in by hand, choose your own photo as the poster, and rate with half stars.",
      "- Tags are your own lists: type Weekend, Family and the movie belongs to both.",
      "- Watched on is filled with today's date when you mark something Saw. You can change or clear it.",
    ]],
    ["Your library", [
      "- The home screen shows posters. Tap a poster to open the movie, and the heart to mark a favorite.",
      "- Use the search box, the filter chips (All, Movies, Series, Watching, Dropped) and Sort to find things.",
      "- Once a movie has tags, a second row of chips appears so you can open one list.",
      "- Cannot decide what to watch? Tap the dice (🎲) for a random pick from your Later list. Tap Pick another until you like one, then Open.",
      "- On a movie's page, Watch on opens a search for that title on Namava and Filimo. Edit changes it, Delete removes it.",
    ]],
    ["Statistics", [
      "The Stats tab shows how many titles you have, the average IMDb rating, your own average, favorites, and the split by type and by status.",
      "- Year in review shows what you watched in one year: totals, hours, top rated, favorite genres and each month. Save as picture keeps or shares it.",
    ]],
    ["Light and dark", [
      "Profile → Appearance: Auto follows your phone, or choose Light or Dark.",
    ]],
    ["Posters and OMDb", [
      "Details and posters come from OMDb. A key is built into the app, so it works right away. If lookups stop working, save your own free key on the Profile screen (omdbapi.com/apikey.aspx).",
      "- Profile → Get missing posters finds a poster for every movie that has none.",
    ]],
    ["Moving your movies", [
      "- Best: sign in with the same account on every device. Nothing else is needed.",
      "- Profile → Backup with posters saves a file with all your movies and pictures. Profile → Add movies from a file puts a backup (or a movies.json from the PC app) back. Movies you already have are never replaced.",
      "- From the PC: run export_for_phone.py to make a file that includes the posters. A plain movies.json has no pictures, so the app looks them up for you.",
    ]],
    ["Install it like an app", [
      "- iPhone: open the site in Safari, tap Share, then Add to Home Screen.",
      "- Android: open the site in Chrome and choose Install app, or install the APK from the Releases page.",
    ]],
    ["Privacy", [
      "With an account, your movies are stored in a private database where only you can read them. Without one, they stay on your device. The app never sells or shares your data.",
    ]],
    ["Something not working?", [
      "- Fill from OMDb says no movie found: check the spelling, or type more of the title.",
      "- No posters after an import: open Profile and press Get missing posters.",
      "- Forgot a profile password (on-device profiles): it cannot be recovered; use a backup file or an account instead.",
      "- Phone changes not showing on another device: open Profile and press Sync now.",
    ]],
  ],
  fa: [
    ["Movie Tracker چیست؟", [
      "جایی برای نگه‌داری همه‌ی فیلم‌ها و سریال‌هایی که دیده‌اید، می‌خواهید ببینید یا رها کرده‌اید؛ همراه با پوستر، امتیاز و محل تماشا.",
      "این برنامه روی وب (هر گوشی یا کامپیوتر)، به‌صورت برنامه‌ی اندروید و به‌صورت برنامه‌ی کامپیوتر کار می‌کند. برنامه‌ی گوشی بدون اینترنت هم کار می‌کند.",
    ]],
    ["شروع کار", [
      "- اگر صفحه‌ی «ورود / ساخت حساب» را می‌بینید: با ایمیل و یک رمز عبور (دست‌کم ۶ نویسه) وارد شوید. فیلم‌های شما در حسابتان ذخیره می‌شوند و روی هر دستگاهی که وارد شوید یکسان‌اند.",
      "- اگر به‌جای آن پروفایل‌ها را می‌بینید: یک پروفایل با نام و رمز عبور بسازید. این فیلم‌ها فقط روی همین دستگاه می‌مانند.",
      "- تا وقتی در صفحه‌ی «پروفایل» روی «خروج» نزنید، وارد می‌مانید.",
    ]],
    ["افزودن فیلم", [
      "- روی دکمه‌ی + بزنید، نام فیلم را بنویسید و «پر کردن از OMDb» را بزنید.",
      "- چون فیلم‌های زیادی نام یکسان دارند، فهرستی همراه با پوستر، سال و نوع نمایش داده می‌شود. فیلم درست را انتخاب کنید. اگر فیلم شما هنوز نیست، «نتایج بیشتر» را بزنید.",
      "- اگر فیلمی با همان نام را از قبل دارید، سال به نام اضافه می‌شود، مثلاً Alien (2023)، تا هر دو نگه داشته شوند.",
      "- می‌توانید همه‌چیز را دستی هم پر کنید، عکس خودتان را به‌عنوان پوستر بگذارید و با نیم‌ستاره امتیاز بدهید.",
      "- برچسب‌ها فهرست‌های خودتان هستند: بنویسید «آخر هفته، خانوادگی» تا فیلم در هر دو فهرست باشد.",
      "- وقتی چیزی را «دیده‌شده» علامت بزنید، «تاریخ تماشا» با تاریخ امروز پر می‌شود. می‌توانید آن را تغییر دهید یا پاک کنید.",
    ]],
    ["کتابخانه‌ی شما", [
      "- صفحه‌ی اصلی پوسترها را نشان می‌دهد. با زدن روی پوستر فیلم باز می‌شود و با قلب می‌توانید آن را به علاقه‌مندی‌ها اضافه کنید.",
      "- با جستجو، دکمه‌های فیلتر (همه، فیلم‌ها، سریال‌ها، در حال تماشا، رها شده) و «مرتب‌سازی» دنبال فیلم بگردید.",
      "- وقتی فیلمی برچسب داشته باشد، ردیف دومی از دکمه‌ها ظاهر می‌شود تا یک فهرست را باز کنید.",
      "- نمی‌دانید چه ببینید؟ روی تاس (🎲) بزنید تا یکی از فیلم‌های فهرست «بعداً» را تصادفی پیشنهاد بدهد. تا وقتی خوشتان بیاید «یکی دیگر» را بزنید، بعد «باز کردن».",
      "- در صفحه‌ی هر فیلم، «تماشا در» جستجوی آن را در نماوا و فیلیمو باز می‌کند. «ویرایش» آن را تغییر می‌دهد و «حذف» آن را پاک می‌کند.",
    ]],
    ["آمار", [
      "زبانه‌ی «آمار» تعداد عنوان‌ها، میانگین امتیاز IMDb، میانگین امتیاز خودتان، علاقه‌مندی‌ها و تفکیک بر اساس نوع و وضعیت را نشان می‌دهد.",
      "- «مرور سال» نشان می‌دهد در یک سال چه دیده‌اید: تعداد، ساعت‌ها، بالاترین امتیازها، ژانرهای محبوب و هر ماه. با «ذخیره به صورت تصویر» آن را نگه دارید یا بفرستید.",
    ]],
    ["روشن و تیره", [
      "پروفایل ← ظاهر برنامه: «خودکار» مثل تنظیم گوشی رفتار می‌کند، یا «روشن» یا «تیره» را انتخاب کنید.",
    ]],
    ["پوسترها و OMDb", [
      "اطلاعات و پوسترها از OMDb می‌آیند. یک کلید در خود برنامه گذاشته شده و فوراً کار می‌کند. اگر جستجو از کار افتاد، در صفحه‌ی «پروفایل» کلید رایگان خودتان را ذخیره کنید (omdbapi.com/apikey.aspx).",
      "- «پروفایل ← گرفتن پوسترهای جاافتاده» برای هر فیلمِ بدون پوستر یک پوستر پیدا می‌کند.",
    ]],
    ["انتقال فیلم‌ها", [
      "- بهترین راه: روی همه‌ی دستگاه‌ها با یک حساب وارد شوید. دیگر کاری لازم نیست.",
      "- «پروفایل ← پشتیبان با پوستر» فایلی با همه‌ی فیلم‌ها و تصویرها می‌سازد. «افزودن فیلم از فایل» پشتیبان (یا movies.json برنامه‌ی کامپیوتر) را برمی‌گرداند. فیلم‌هایی که دارید هرگز جایگزین نمی‌شوند.",
      "- از کامپیوتر: فایل export_for_phone.py را اجرا کنید تا فایلی همراه با پوسترها ساخته شود. movies.json ساده تصویر ندارد، پس برنامه خودش پوسترها را پیدا می‌کند.",
    ]],
    ["نصب مثل یک برنامه", [
      "- آیفون: سایت را در Safari باز کنید، روی «Share» و سپس «Add to Home Screen» بزنید.",
      "- اندروید: سایت را در Chrome باز کنید و «Install app» را بزنید، یا فایل APK را از صفحه‌ی Releases نصب کنید.",
    ]],
    ["حریم خصوصی", [
      "با داشتن حساب، فیلم‌های شما در یک پایگاه‌داده‌ی خصوصی نگه‌داری می‌شوند که فقط خودتان می‌توانید آن‌ها را بخوانید. بدون حساب، فیلم‌ها فقط روی دستگاه شما می‌مانند. برنامه هرگز داده‌های شما را نمی‌فروشد و با کسی به اشتراک نمی‌گذارد.",
    ]],
    ["چیزی کار نمی‌کند؟", [
      "- «پر کردن از OMDb» می‌گوید فیلمی پیدا نشد: املای نام را بررسی کنید یا بخش بیشتری از نام را بنویسید.",
      "- بعد از افزودن از فایل پوستر نیست: به «پروفایل» بروید و «گرفتن پوسترهای جاافتاده» را بزنید.",
      "- رمز پروفایل روی دستگاه را فراموش کرده‌اید: بازیابی نمی‌شود؛ از فایل پشتیبان یا حساب کاربری استفاده کنید.",
      "- تغییرات گوشی روی دستگاه دیگر دیده نمی‌شود: به «پروفایل» بروید و «همگام‌سازی» را بزنید.",
    ]],
  ],
};

const LANGS = [["en", "English"], ["fa", "فارسی"]];

export function renderHelp(root) {
  const body = h("div", { class: "help" });
  let current = getLang();

  function draw() {
    body.dir = current === "fa" ? "rtl" : "ltr";
    body.lang = current;
    body.replaceChildren(
      ...GUIDE[current].flatMap(([heading, lines]) => [
        h("h3", {}, heading),
        ...renderLines(lines),
      ])
    );
  }

  // groups consecutive "- " lines into one list
  function renderLines(lines) {
    const out = [];
    let list = null;
    for (const line of lines) {
      if (line.startsWith("- ")) {
        if (!list) { list = h("ul", {}); out.push(list); }
        list.append(h("li", {}, line.slice(2)));
      } else {
        list = null;
        out.push(h("p", {}, line));
      }
    }
    return out;
  }

  const picker = chips(LANGS, current, (value) => { current = value; draw(); });
  draw();

  pageShell(root, t("How to use Movie Tracker"), [
    h("div", { class: "scroll" }, h("div", { class: "page" }, h("div", { class: "help-lang" }, picker),
      h("button", { type: "button", class: "btn block", onclick: showTour }, t("Show the welcome tour again")), body)),
  ]);
}
