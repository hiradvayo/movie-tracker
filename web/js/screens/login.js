// Login: pick a profile, enter its password, or create a new profile.
import { h, dateOnly } from "../util.js";
import { avatar } from "../ui.js";
import * as store from "../store.js";
import * as cloud from "../cloud.js";
import * as sync from "../sync.js";
import { t, getLang, setLang, LANGUAGES } from "../i18n.js";
import { go } from "../shell.js";

export async function renderLogin(root, onDone) {
  const inner = h("div", { class: "login-inner" });
  root.replaceChildren(h("main", { class: "screen login" }, inner));

  let failures = 0;
  let lockedUntil = 0;

  // language switch and help link, shown under every login screen
  const extras = () => h("div", { class: "login-extras" },
    LANGUAGES.map(([code, name]) =>
      h("button", { type: "button", class: `link-btn ${code === getLang() ? "on" : ""}`.trim(), onclick: () => { if (code !== getLang()) setLang(code); } }, name)),
    h("button", { type: "button", class: "link-btn", onclick: () => go("/help") }, t("Help"))
  );

  const header = () => [
    h("div", { class: "logo", "aria-hidden": "true" }, "🎬"),
    h("h1", {}, "Movie Tracker"),
  ];

  // parts may contain lists and empty slots; flatten and skip the empty ones
  // (replaceChildren would otherwise turn a missing element into the text "null")
  const show = (...parts) => {
    const nodes = [...header(), ...parts, extras()].flat(Infinity).filter((node) => node !== null && node !== undefined && node !== false);
    inner.replaceChildren(...nodes);
  };

  // ---- cloud account: email + password, movies follow you to every device
  function showCloud(mode) {
    const creating = mode === "create";
    const email = h("input", { type: "email", class: "input", autocomplete: "email", autocapitalize: "off", spellcheck: "false", inputmode: "email", "aria-label": t("Email") });
    const password = h("input", { type: "password", class: "input", autocomplete: creating ? "new-password" : "current-password", "aria-label": t("Password") });
    const confirm = h("input", { type: "password", class: "input", autocomplete: "new-password", "aria-label": t("Confirm password") });
    const error = h("p", { class: "error", role: "alert" });
    const button = h("button", { type: "button", class: "btn primary block", onclick: () => submit() }, creating ? t("Create account") : t("Sign in"));

    for (const input of [email, password, confirm]) {
      input.addEventListener("keydown", (event) => { if (event.key === "Enter") submit(); });
    }

    async function submit() {
      error.textContent = "";
      if (Date.now() < lockedUntil) { error.textContent = t("Please wait a moment and try again."); return; }
      if (creating && password.value !== confirm.value) { error.textContent = t("The two passwords do not match."); return; }

      button.disabled = true;
      button.textContent = creating ? t("Creating...") : t("Signing in...");
      try {
        let user;
        if (creating) {
          const result = await cloud.signUp(email.value, password.value);
          if (result.needsConfirmation) {
            show(
              h("h2", {}, t("Check your email")),
              h("p", { class: "lead" }, t("We sent a confirmation link to {email}. Tap it, then come back and sign in.", { email: email.value.trim() })),
              h("button", { type: "button", class: "btn primary block", onclick: () => showCloud("signin") }, t("Go to sign in"))
            );
            return;
          }
          user = result.user;
        } else {
          user = await cloud.signIn(email.value, password.value);
        }

        button.textContent = t("Loading your movies...");
        await sync.syncNow(user.id);           // offline? the copy on this device is used
        onDone(cloudProfile(user));
      } catch (problem) {
        failures += 1;
        lockedUntil = Date.now() + Math.min(5, failures) * 1000;
        error.textContent = problem.message || t("Could not sign in.");
        button.textContent = creating ? t("Create account") : t("Sign in");
      } finally {
        button.disabled = false;
      }
    }

    show(
      h("h2", {}, creating ? t("Create your account") : t("Sign in")),
      h("p", { class: "lead" }, creating
        ? t("Your movies are saved to your account, so they are the same on every phone and computer you sign in on.")
        : t("Sign in to see your movies on this device.")),
      h("label", { class: "field" }, h("span", {}, t("Email")), email),
      h("label", { class: "field" }, h("span", {}, creating ? t("Password (at least {n} characters)", { n: cloud.MIN_PASSWORD_LENGTH }) : t("Password")), password),
      creating ? h("label", { class: "field" }, h("span", {}, t("Confirm password")), confirm) : null,
      error,
      button,
      h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: () => showCloud(creating ? "signin" : "create") },
        creating ? t("I already have an account") : t("Create an account")),
      h("button", { type: "button", class: "btn link block", style: { marginTop: "10px" }, onclick: showPicker }, t("Use a profile on this device only"))
    );

    email.focus();
  }

  async function showPicker() {
    const people = await store.listProfiles();
    if (!people.length) return showCreate(true);

    show(
      h("h2", {}, t("Who's watching?")),
      h("p", { class: "lead" }, t("Choose your profile to continue.")),
      people.map((person) =>
        h("button", { type: "button", class: "profile-card", onclick: () => showPassword(person) },
          avatar(person.name, 48),
          h("div", { class: "who" },
            h("strong", {}, person.name),
            h("small", {}, person.lastLogin ? t("Last used {date}", { date: dateOnly(person.lastLogin) }) : t("New profile"))
          ),
          h("span", { class: "arrow", "aria-hidden": "true" }, "›")
        )
      ),
      h("button", { type: "button", class: "btn block", onclick: () => showCreate(false) }, t("+  New profile")),
      cloud.enabled ? h("button", { type: "button", class: "btn link block", style: { marginTop: "10px" }, onclick: () => showCloud("signin") }, t("Sign in to your account instead")) : null
    );
  }

  function showPassword(person) {
    failures = 0;
    const error = h("p", { class: "error", role: "alert" });
    const input = h("input", {
      type: "password", class: "input", autocomplete: "current-password", "aria-label": t("Password"),
      onkeydown: (event) => { if (event.key === "Enter") submit(); },
    });
    const button = h("button", { type: "button", class: "btn primary block", onclick: () => submit() }, t("Log in"));

    async function submit() {
      if (Date.now() < lockedUntil) {
        error.textContent = t("Please wait a moment and try again.");
        return;
      }

      button.disabled = true;
      try {
        const profile = await store.authenticate(person.id, input.value);

        if (!profile) {
          failures += 1;
          lockedUntil = Date.now() + Math.min(5, failures) * 1000;
          input.value = "";
          error.textContent = t("That password is not right. Try again.");
          return;
        }

        onDone(profile);
      } catch (problem) {
        error.textContent = problem.message;
      } finally {
        button.disabled = false;
      }
    }

    show(
      h("div", { class: "center", style: { marginTop: "26px" } },
        avatar(person.name, 84),
        h("strong", {}, t("Welcome back, {name}", { name: person.name })),
        h("span", { class: "lead", style: { margin: 0 } }, t("Enter your password to continue."))
      ),
      h("label", { class: "field" }, h("span", {}, t("Password")), input),
      error,
      button,
      h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: showPicker }, t("←  Back to profiles"))
    );

    input.focus();
  }

  function showCreate(first) {
    const name = h("input", { class: "input", autocomplete: "off", autocapitalize: "words", "aria-label": t("Profile name") });
    const password = h("input", { type: "password", class: "input", autocomplete: "new-password", "aria-label": t("Password") });
    const confirm = h("input", { type: "password", class: "input", autocomplete: "new-password", "aria-label": t("Confirm password") });
    const error = h("p", { class: "error", role: "alert" });
    const button = h("button", { type: "button", class: "btn primary block", onclick: () => submit() }, t("Create profile"));

    for (const input of [name, password, confirm]) {
      input.addEventListener("keydown", (event) => { if (event.key === "Enter") submit(); });
    }

    async function submit() {
      if (password.value !== confirm.value) {
        error.textContent = t("The two passwords do not match.");
        return;
      }

      button.disabled = true;
      try {
        const created = await store.createProfile(name.value, password.value);
        const profile = await store.authenticate(created.id, password.value);
        onDone(profile);
      } catch (problem) {
        error.textContent = problem.message || t("Could not create the profile.");
      } finally {
        button.disabled = false;
      }
    }

    show(
      h("h2", {}, first ? t("Create your profile") : t("Create a profile")),
      h("p", { class: "lead" }, t("Your movies are stored on this phone, separately for each profile.")),
      h("label", { class: "field" }, h("span", {}, t("Profile name")), name),
      h("label", { class: "field" }, h("span", {}, t("Password (at least {n} characters)", { n: 4 })), password),
      h("label", { class: "field" }, h("span", {}, t("Confirm password")), confirm),
      error,
      button,
      first ? null : h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: showPicker }, t("←  Back to profiles")),
      cloud.enabled ? h("button", { type: "button", class: "btn link block", style: { marginTop: "10px" }, onclick: () => showCloud("signin") }, t("Sign in to your account instead")) : null
    );

    name.focus();
  }

  await (cloud.enabled ? showCloud("signin") : showPicker());
}

/** The profile object the rest of the app uses for a signed-in cloud account. */
export function cloudProfile(user) {
  return { id: user.id, name: user.email, created: user.created || "", lastLogin: new Date().toISOString(), cloud: true, email: user.email };
}
