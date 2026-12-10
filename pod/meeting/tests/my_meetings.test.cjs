/**
 * @file Esup-Pod tests for the meetings list and its action forms.
 */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");

const script = fs.readFileSync(path.join(__dirname, "../static/js/my_meetings.js"), "utf8");

/** Load the page script with a simulated DOM and request environment. */
function loadScript(document, window, overrides = {}) {
  const context = vm.createContext({
    document: {
      addEventListener() {},
      getElementById: () => null,
      querySelectorAll: () => [],
      ...document,
    },
    window,
    gettext: (value) => value,
    AbortController,
    setTimeout,
    clearTimeout,
    ...overrides,
  });
  vm.runInContext(script, context);
  return context;
}

test("visible meetings refresh their controls, section and shortcuts", async () => {
  const controls = [];
  const start = { classList: { toggle: (...args) => controls.push(["start", ...args]) } };
  const actions = { classList: { toggle: (...args) => controls.push(["actions", ...args]) } };
  const inactive = { classList: { toggle() {} } };
  const item = { dataset: { meetingStart: "2" } };
  const source = {
    dataset: { meetingGroup: "upcoming" },
    querySelector: () => null,
    hasAttribute: () => false,
  };
  const following = { dataset: { meetingStart: "3" } };
  const grid = { children: [following], insertBefore: (...args) => moved.push(args) };
  const destination = {
    dataset: { meetingGroup: "running" },
    hidden: true,
    querySelector: (selector) => selector === ".meeting-card" ? card : grid,
    hasAttribute: () => false,
  };
  const upcomingShortcut = { hidden: false };
  const runningShortcut = { hidden: true };
  const selectors = {
    '[data-meeting-group="running"]': destination,
    '[data-meeting-group-link="upcoming"]': upcomingShortcut,
    '[data-meeting-group-link="running"]': runningShortcut,
  };
  const moved = [];
  const requests = [];
  const card = {
    dataset: { meetingStatusUrl: "/meeting/status/1-room/", meetingScheduled: "true" },
    classList: { toggle() {} },
    parentElement: item,
    closest: () => source,
    querySelector: (selector) => ({
      "[data-meeting-start-action]": start,
      "[data-meeting-running-actions]": actions,
      "[data-meeting-inactive]": inactive,
    })[selector],
  };
  let visibilityChanged;
  class Observer {
    constructor(callback) { visibilityChanged = callback; }
    observe(target) { assert.equal(target, card); }
    unobserve(target) { assert.equal(target, card); }
  }
  loadScript(
    {
      querySelectorAll: (selector) => selector === "[data-meeting-status-url]" ? [card] : [],
      querySelector: (selector) => selectors[selector] ?? null,
    },
    { IntersectionObserver: Observer },
    {
      IntersectionObserver: Observer,
      fetch: async (url) => {
        requests.push(url);
        return { ok: true, json: async () => ({ status: true }) };
      },
    },
  );
  visibilityChanged([{ target: card, isIntersecting: false }]);
  assert.deepEqual(requests, []);
  visibilityChanged([{ target: card, isIntersecting: true }]);
  await new Promise((resolve) => setImmediate(resolve));

  assert.deepEqual(requests, [card.dataset.meetingStatusUrl]);
  assert.deepEqual(controls, [["start", "d-none", true], ["actions", "d-none", false]]);
  assert.deepEqual(moved, [[item, following]]);
  assert.equal(source.hidden, true);
  assert.equal(destination.hidden, false);
  assert.equal(upcomingShortcut.hidden, true);
  assert.equal(runningShortcut.hidden, false);
});

test("the past shortcut becomes available when a meeting ends in the all-meetings list", () => {
  const shortcut = { hidden: true };
  const source = {
    dataset: { meetingGroup: "running" },
    hasAttribute: () => false,
    querySelector: () => null,
  };
  const item = { dataset: { meetingStart: "1" } };
  const grid = {
    children: [],
    insertBefore(meeting) { this.children.push(meeting); },
  };
  const past = {
    dataset: { meetingGroup: "past" },
    hasAttribute: () => false,
    querySelector: (selector) => selector === ".meeting-card" ? grid.children[0] ?? null : grid,
  };
  const selectors = {
    '[data-meeting-group="past"]': past,
    '[data-meeting-group-link="past"]': shortcut,
  };
  const context = loadScript(
    { querySelector: (selector) => selectors[selector] ?? null },
    {},
  );
  context.placeMeetingCard({ closest: () => source, parentElement: item }, "past");
  assert.equal(past.hidden, false);
  assert.equal(shortcut.hidden, false);
});

test("starting a meeting stops polling after ten unavailable responses", async () => {
  const handlers = {};
  const start = { classList: { contains: () => false } };
  const card = {
    isConnected: true,
    dataset: { meetingStatusUrl: "/meeting/status/1-room/" },
    querySelector: () => start,
  };
  let attempts = 0;
  loadScript(
    { addEventListener: (name, callback) => { handlers[name] = callback; } },
    {},
    {
      setTimeout: (callback, delay) => { if (delay === 3000) queueMicrotask(callback); },
      clearTimeout() {},
      fetch: async () => { attempts++; return { ok: false }; },
    },
  );
  await handlers.click({ target: { closest: () => ({ closest: () => card }) } });
  assert.equal(attempts, 10);
  assert.equal(card.dataset.meetingPending, undefined);
});

test("ending a meeting submits a CSRF-protected form only after confirmation", () => {
  const button = { append() {} };
  const form = {
    method: "post",
    csrfmiddlewaretoken: "csrf-token",
    querySelector: () => button,
    addEventListener(name, callback) { this[name] = callback; },
  };
  const footer = { childElementCount: 1, append: (value) => assert.equal(value, form) };
  const template = { content: { firstElementChild: { cloneNode: () => form } } };
  const context = loadScript(
    {
      getElementById: (id) => id === "meetingActionForm" ? template : null,
      createElement: () => ({ setAttribute() {} }),
      body: { style: {} },
    },
    { confirm: () => false },
  );
  context.renderMeetingActions(footer, { bsMeetingEndUrl: "/meeting/end/1-room/" });

  assert.equal(form.action, "/meeting/end/1-room/");
  assert.equal(form.method, "post");
  assert.equal(form.csrfmiddlewaretoken, "csrf-token");
  let cancelled = false;
  form.submit({ preventDefault: () => { cancelled = true; } });
  assert.equal(cancelled, true);
  assert.equal(button.disabled, undefined);

  context.window.confirm = () => true;
  form.submit({ preventDefault: () => assert.fail("Confirmed action was cancelled") });
  assert.equal(button.disabled, true);
});
