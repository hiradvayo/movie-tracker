// Login: pick a profile, enter its password, or create a new profile.
import { h, dateOnly } from "../util.js";
import { avatar } from "../ui.js";
import * as store from "../store.js";
import * as cloud from "../cloud.js";
import * as sync from "../sync.js";

export async function renderLogin(root, onDone) {
  const inner = h("div", { class: "login-inner" });
  root.replaceChildren(h("main", { class: "screen login" }, inner));

  let failures = 0;
  let lockedUntil = 0;

  const header = () => [
    h("div", { class: "logo", "aria-hidden": "true" }, "🎬"),
    h("h1", {}, "Movie Tracker"),
  ];

  // parts may contain lists and empty slots; flatten and skip the empty ones
  // (replaceChildren would otherwise turn a missing element into the text "null")
  const show = (...parts) => {
    const nodes = [...header(), ...parts].flat(Infinity).filter((node) => node !== null && node !== undefined && node !== false);
    inner.replaceChildren(...nodes);
  };

  // ---- cloud account: email + password, movies follow you to every device
  function showCloud(mode) {
    const creating = mode === "create";
    const email = h("input", { type: "email", class: "input", autocomplete: "email", autocapitalize: "off", spellcheck: "false", inputmode: "email", "aria-label": "Email" });
    const password = h("input", { type: "password", class: "input", autocomplete: creating ? "new-password" : "current-password", "aria-label": "Password" });
    const confirm = h("input", { type: "password", class: "input", autocomplete: "new-password", "aria-label": "Confirm password" });
    const error = h("p", { class: "error", role: "alert" });
    const button = h("button", { type: "button", class: "btn primary block", onclick: () => submit() }, creating ? "Create account" : "Sign in");

    for (const input of [email, password, confirm]) {
      input.addEventListener("keydown", (event) => { if (event.key === "Enter") submit(); });
    }

    async function submit() {
      error.textContent = "";
      if (Date.now() < lockedUntil) { error.textContent = "Please wait a moment and try again."; return; }
      if (creating && password.value !== confirm.value) { error.textContent = "The two passwords do not match."; return; }

      button.disabled = true;
      button.textContent = creating ? "Creating..." : "Signing in...";
      try {
        let user;
        if (creating) {
          const result = await cloud.signUp(email.value, password.value);
          if (result.needsConfirmation) {
            show(
              h("h2", {}, "Check your email"),
              h("p", { class: "lead" }, `We sent a confirmation link to ${email.value.trim()}. Tap it, then come back and sign in.`),
              h("button", { type: "button", class: "btn primary block", onclick: () => showCloud("signin") }, "Go to sign in")
            );
            return;
          }
          user = result.user;
        } else {
          user = await cloud.signIn(email.value, password.value);
        }

        button.textContent = "Loading your movies...";
        await sync.syncNow(user.id);           // offline? the copy on this device is used
        onDone(cloudProfile(user));
      } catch (problem) {
        failures += 1;
        lockedUntil = Date.now() + Math.min(5, failures) * 1000;
        error.textContent = problem.message || "Could not sign in.";
        button.textContent = creating ? "Create account" : "Sign in";
      } finally {
        button.disabled = false;
      }
    }

    show(
      h("h2", {}, creating ? "Create your account" : "Sign in"),
      h("p", { class: "lead" }, creating
        ? "Your movies are saved to your account, so they are the same on every phone and computer you sign in on."
        : "Sign in to see your movies on this device."),
      h("label", { class: "field" }, h("span", {}, "Email"), email),
      h("label", { class: "field" }, h("span", {}, creating ? `Password (at least ${cloud.MIN_PASSWORD_LENGTH} characters)` : "Password"), password),
      creating ? h("label", { class: "field" }, h("span", {}, "Confirm password"), confirm) : null,
      error,
      button,
      h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: () => showCloud(creating ? "signin" : "create") },
        creating ? "I already have an account" : "Create an account"),
      h("button", { type: "button", class: "btn link block", style: { marginTop: "10px" }, onclick: showPicker }, "Use a profile on this device only")
    );

    email.focus();
  }

  async function showPicker() {
    const people = await store.listProfiles();
    if (!people.length) return showCreate(true);

    show(
      h("h2", {}, "Who's watching?"),
      h("p", { class: "lead" }, "Choose your profile to continue."),
      people.map((person) =>
        h("button", { type: "button", class: "profile-card", onclick: () => showPassword(person) },
          avatar(person.name, 48),
          h("div", { class: "who" },
            h("strong", {}, person.name),
            h("small", {}, person.lastLogin ? `Last used ${dateOnly(person.lastLogin)}` : "New profile")
          ),
          h("span", { class: "arrow", "aria-hidden": "true" }, "›")
        )
      ),
      h("button", { type: "button", class: "btn block", onclick: () => showCreate(false) }, "+  New profile"),
      cloud.enabled ? h("button", { type: "button", class: "btn link block", style: { marginTop: "10px" }, onclick: () => showCloud("signin") }, "Sign in to your account instead") : null
    );
  }

  function showPassword(person) {
    failures = 0;
    const error = h("p", { class: "error", role: "alert" });
    const input = h("input", {
      type: "password", class: "input", autocomplete: "current-password", "aria-label": "Password",
      onkeydown: (event) => { if (event.key === "Enter") submit(); },
    });
    const button = h("button", { type: "button", class: "btn primary block", onclick: () => submit() }, "Log in");

    async function submit() {
      if (Date.now() < lockedUntil) {
        error.textContent = "Please wait a moment and try again.";
        return;
      }

      button.disabled = true;
      try {
        const profile = await store.authenticate(person.id, input.value);

        if (!profile) {
          failures += 1;
          lockedUntil = Date.now() + Math.min(5, failures) * 1000;
          input.value = "";
          error.textContent = "That password is not right. Try again.";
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
        h("strong", {}, `Welcome back, ${person.name}`),
        h("span", { class: "lead", style: { margin: 0 } }, "Enter your password to continue.")
      ),
      h("label", { class: "field" }, h("span", {}, "Password"), input),
      error,
      button,
      h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: showPicker }, "←  Back to profiles")
    );

    input.focus();
  }

  function showCreate(first) {
    const name = h("input", { class: "input", autocomplete: "off", autocapitalize: "words", "aria-label": "Profile name" });
    const password = h("input", { type: "password", class: "input", autocomplete: "new-password", "aria-label": "Password" });
    const confirm = h("input", { type: "password", class: "input", autocomplete: "new-password", "aria-label": "Confirm password" });
    const error = h("p", { class: "error", role: "alert" });
    const button = h("button", { type: "button", class: "btn primary block", onclick: () => submit() }, "Create profile");

    for (const input of [name, password, confirm]) {
      input.addEventListener("keydown", (event) => { if (event.key === "Enter") submit(); });
    }

    async function submit() {
      if (password.value !== confirm.value) {
        error.textContent = "The two passwords do not match.";
        return;
      }

      button.disabled = true;
      try {
        const created = await store.createProfile(name.value, password.value);
        const profile = await store.authenticate(created.id, password.value);
        onDone(profile);
      } catch (problem) {
        error.textContent = problem.message || "Could not create the profile.";
      } finally {
        button.disabled = false;
      }
    }

    show(
      h("h2", {}, first ? "Create your profile" : "Create a profile"),
      h("p", { class: "lead" }, "Your movies are stored on this phone, separately for each profile."),
      h("label", { class: "field" }, h("span", {}, "Profile name"), name),
      h("label", { class: "field" }, h("span", {}, "Password (at least 4 characters)"), password),
      h("label", { class: "field" }, h("span", {}, "Confirm password"), confirm),
      error,
      button,
      first ? null : h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: showPicker }, "←  Back to profiles"),
      cloud.enabled ? h("button", { type: "button", class: "btn link block", style: { marginTop: "10px" }, onclick: () => showCloud("signin") }, "Sign in to your account instead") : null
    );

    name.focus();
  }

  await (cloud.enabled ? showCloud("signin") : showPicker());
}

/** The profile object the rest of the app uses for a signed-in cloud account. */
export function cloudProfile(user) {
  return { id: user.id, name: user.email, created: user.created || "", lastLogin: new Date().toISOString(), cloud: true, email: user.email };
}
