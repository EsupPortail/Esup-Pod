/* Esup-Pod My Meetings JS */

/* exported displayLoader */

/**
 * Read the current status with a deadline for the request.
 * @param {HTMLElement} card The meeting card.
 * @returns {Promise<boolean|null>} The running state or null if unavailable.
 */
async function fetchMeetingStatus(card) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(card.dataset.meetingStatusUrl, {
      cache: "no-store",
      signal: controller.signal,
    });
    return response.ok ? (await response.json()).status : null;
  } catch {
    return null;
  } finally {
    clearTimeout(timeout);
  }
}

/**
 * Show the actions for a confirmed running state.
 * @param {HTMLElement} card The meeting card.
 * @param {boolean} running Whether the meeting is running.
 */
function updateMeetingCardStatus(card, running) {
  const startLink = card.querySelector("[data-meeting-start-action]");
  if (running) window.bootstrap?.Tooltip?.getInstance(startLink)?.hide();
  startLink.classList.toggle("d-none", running);
  card
    .querySelector("[data-meeting-running-actions]")
    .classList.toggle("d-none", !running);

  const inactive = card.querySelector("[data-meeting-inactive]");
  if (!inactive) return;
  const scheduled = card.dataset.meetingScheduled === "true";
  inactive.classList.toggle("d-none", running || scheduled);
  card.classList.toggle("meeting-card-inactive", !running && !scheduled);
  placeMeetingCard(card, running ? "running" : scheduled ? "upcoming" : "past");
}

/**
 * Move a meeting to its refreshed section while preserving chronological order.
 * @param {HTMLElement} card The meeting card.
 * @param {string} group The destination section.
 */
function placeMeetingCard(card, group) {
  const source = card.closest("[data-meeting-group]");
  const destination = document.querySelector(`[data-meeting-group="${group}"]`);
  if (!source || !destination || source === destination) return;

  const item = card.parentElement;
  const grid = destination.querySelector(".pod-infinite-container");
  const start = Number(item.dataset.meetingStart);
  const following = Array.from(grid.children).find((candidate) => {
    const candidateStart = Number(candidate.dataset.meetingStart);
    return group === "past" ? candidateStart < start : candidateStart > start;
  });
  grid.insertBefore(item, following ?? null);
  for (const section of [source, destination]) {
    section.hidden =
      section.hasAttribute("data-meeting-group-disabled") ||
      !section.querySelector(".meeting-card");
    const shortcut = document.querySelector(
      `[data-meeting-group-link="${section.dataset.meetingGroup}"]`,
    );
    if (shortcut) shortcut.hidden = section.hidden;
  }
}

if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver((entries) => {
    for (const { target: card, isIntersecting } of entries) {
      if (!isIntersecting) continue;
      observer.unobserve(card);
      fetchMeetingStatus(card).then((running) => {
        if (typeof running === "boolean" && !card.dataset.meetingPending) {
          updateMeetingCardStatus(card, running);
        }
      });
    }
  });
  document
    .querySelectorAll("[data-meeting-status-url]")
    .forEach((card) => observer.observe(card));
}

document.addEventListener("click", async (event) => {
  const card = event.target
    .closest("[data-meeting-open]")
    ?.closest(".meeting-card");
  const startLink = card?.querySelector("[data-meeting-start-action]");
  if (
    !startLink ||
    startLink.classList.contains("d-none") ||
    card.dataset.meetingPending
  )
    return;

  card.dataset.meetingPending = "true";
  try {
    for (let attempt = 0; attempt < 10 && card.isConnected; attempt += 1) {
      await new Promise((resolve) => setTimeout(resolve, 3000));
      if ((await fetchMeetingStatus(card)) === true) {
        updateMeetingCardStatus(card, true);
        break;
      }
    }
  } finally {
    delete card.dataset.meetingPending;
  }
});

const meetingModal = document.getElementById("meetingModal");
if (meetingModal) {
  const title = meetingModal.querySelector(".modal-title");
  const loading = meetingModal.querySelector("[data-meeting-details-loading]");
  const error = meetingModal.querySelector("[data-meeting-details-error]");
  const content = meetingModal.querySelector("[data-meeting-details-content]");
  const actions = meetingModal.querySelector("[data-meeting-details-actions]");
  let pendingRequest;

  error.querySelector("span").textContent = gettext(
    "Unable to find information about the meeting",
  );

  meetingModal.addEventListener("show.bs.modal", async ({ relatedTarget }) => {
    if (!relatedTarget) return;

    pendingRequest?.abort();
    const controller = new AbortController();
    pendingRequest = controller;

    const meeting = relatedTarget.dataset;
    title.textContent = meeting.bsMeetingTitle;
    content.replaceChildren();
    actions.replaceChildren();
    actions.hidden = true;
    error.hidden = true;
    loading.hidden = false;

    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const url = new URL(meeting.bsMeetingInfoUrl, window.location.href);
      url.searchParams.set("format", "html");
      const response = await fetch(url, {
        cache: "no-store",
        signal: controller.signal,
      });
      if (
        !response.ok ||
        response.redirected ||
        !response.headers.get("content-type")?.startsWith("text/html")
      ) {
        throw Error(response.statusText);
      }

      const html = await response.text();
      if (pendingRequest !== controller) return;

      // The details fragment is rendered by Django with autoescaping enabled.
      content.innerHTML = html;
      renderMeetingActions(actions, meeting);
    } catch {
      if (pendingRequest === controller) error.hidden = false;
    } finally {
      clearTimeout(timeout);
      if (pendingRequest === controller) {
        loading.hidden = true;
        pendingRequest = undefined;
      }
    }
  });

  meetingModal.addEventListener("hide.bs.modal", () => {
    pendingRequest?.abort();
    pendingRequest = undefined;
  });
}

/**
 * Fill the dialog footer with the controls available for this meeting.
 * @param {HTMLElement} footer The dialog's footer.
 * @param {DOMStringMap} meeting The action URLs and webinar flag on the trigger.
 */
function renderMeetingActions(footer, meeting) {
  const isWebinar = meeting.bsMeetingWebinar === "True";
  const actions = [
    [
      meeting.bsMeetingToggleChatUrl,
      "btn-secondary",
      "bi-chat-text",
      gettext("Display/hide the chat"),
      false,
    ],
    [
      meeting.bsMeetingRestartLiveUrl,
      "btn-primary",
      "bi-broadcast",
      gettext("Restart only the live"),
    ],
    [
      meeting.bsMeetingEndLiveUrl,
      "btn-secondary",
      "bi-stop-circle",
      gettext("End only the live"),
    ],
    [
      meeting.bsMeetingEndUrl,
      "btn-danger",
      "bi-stop-circle-fill",
      isWebinar
        ? gettext("End the webinar (meeting and live)")
        : gettext("End the meeting"),
    ],
  ];

  const formTemplate = document.getElementById("meetingActionForm");
  for (const [url, variant, iconClass, label, confirm = true] of actions) {
    if (!url) continue;

    const form = formTemplate.content.firstElementChild.cloneNode(true);
    form.action = url;
    const button = form.querySelector("button");
    const icon = document.createElement("i");
    button.className = `btn btn-sm ${variant}`;
    icon.className = `bi ${iconClass} me-2`;
    icon.setAttribute("aria-hidden", "true");
    button.append(icon, label);
    form.addEventListener("submit", (event) => {
      if (confirm && !window.confirm(label)) {
        event.preventDefault();
        return;
      }
      button.disabled = true;
      displayLoader();
    });
    footer.append(form);
  }
  footer.hidden = !footer.childElementCount;
}

var copyButtons = document.querySelectorAll(".pod-btn-copy");
copyButtons.forEach(function (elt) {
  elt.addEventListener("click", function () {
    const input_id = this.dataset.copyvalue;
    copyValue(input_id);
  });
});

/**
 * Copy a value in client clipboard, then display a feedback.
 * @param  {String} value The value to be copied
 * @return {void}
 */
function copyValue(value) {
  if (navigator.clipboard) {
    navigator.clipboard
      .writeText(value)
      .then(() => {
        showalert(gettext("Text copied."), "alert-info");
      })
      .catch(() => {
        showalert(gettext("Something went wrong."), "alert-danger");
      });
  } else {
    showalert(
      gettext("Functionality accessible only in HTTPS, on a recent browser."),
      "alert-danger",
    );
  }
}

/**
 * Display a loading cursor.
 */
function displayLoader() {
  document.body.style.cursor = "wait";
}
