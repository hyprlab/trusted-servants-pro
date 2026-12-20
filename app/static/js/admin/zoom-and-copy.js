// SPDX-License-Identifier: AGPL-3.0-or-later
// Secrets and Zoom: password reveal, copy buttons, the guided Zoom
// launcher, its image lightbox, Retrieve code (OTP) and show-more text.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function () {
  const { closeModal, openModal } = window.tspAdmin;

  // Password reveal toggles (auto-hide after 10s)
  document.querySelectorAll(".reveal-btn").forEach(btn => {
    let hideTimer = null;
    const hide = (pwEl) => {
      pwEl.textContent = "••••••••";
      pwEl.dataset.revealed = "0";
      btn.textContent = "Reveal";
      if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
    };
    btn.addEventListener("click", async () => {
      const pwEl = btn.parentElement.querySelector(".pw-field");
      if (!pwEl) return;
      if (pwEl.dataset.revealed === "1") { hide(pwEl); return; }
      let value = pwEl.dataset.pw || pwEl.dataset.copy;
      if (!value && btn.dataset.revealUrl) {
        try {
          const r = await fetch(btn.dataset.revealUrl);
          const j = await r.json();
          value = j.password || "";
          pwEl.dataset.copy = value;
        } catch (e) { return; }
      }
      if (!value) return;
      pwEl.textContent = value;
      pwEl.dataset.revealed = "1";
      btn.textContent = "Hide";
      if (hideTimer) clearTimeout(hideTimer);
      hideTimer = setTimeout(() => hide(pwEl), 10000);
    });
  });

  // Click-to-copy buttons. Delegated, so chips on a page swapped in
  // (a File Browser file's path) copy too. copyText (below) falls back
  // to a hidden textarea where the clipboard API is off (plain http).
  document.addEventListener("click", async e => {
    const btn = e.target.closest && e.target.closest(".copy-btn");
    if (!btn) return;
    try {
      let value = btn.dataset.copy;
      if (!value && btn.dataset.copyUrl) {
        const r = await fetch(btn.dataset.copyUrl);
        const j = await r.json();
        value = j.password || j.value || "";
      }
      if (!value || !(await copyText(value))) throw new Error("not copied");
      const original = btn.dataset.tip;
      btn.dataset.tip = "Copied!";
      btn.classList.add("copied");
      setTimeout(() => { btn.dataset.tip = original; btn.classList.remove("copied"); }, 1200);
    } catch (err) { btn.dataset.tip = "Copy failed"; }
  });

  // Reveal Zoom password
  document.querySelectorAll("[data-reveal]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.reveal;
      const target = document.getElementById("pw-" + id);
      if (target.textContent) { target.textContent = ""; btn.textContent = "Show password"; return; }
      try {
        const url = btn.dataset.revealUrl || `/zoom-accounts/${id}/reveal`;
        const r = await fetch(url);
        const j = await r.json();
        target.textContent = j.password;
        btn.textContent = "Hide";
      } catch (e) { target.textContent = "(error)"; }
    });
  });

  // ── Guided Zoom launcher wizard ──────────────────────────────────
  // Stepped modal that walks a host through sign-in → OTP → start.
  // Lives on the backend meeting detail page (online/hybrid meetings).
  (function initZoomGuide() {
    const modal = document.getElementById("zoom-guide-modal");
    if (!modal) return;
    const panels = Array.from(modal.querySelectorAll(".zg-panel"));
    const dots = Array.from(modal.querySelectorAll("[data-step-dot]"));
    const total = panels.length;
    const backBtn = modal.querySelector("[data-zg-back]");
    const nextBtn = modal.querySelector("[data-zg-next]");
    const skipBtn = modal.querySelector("[data-zg-skip]");
    const finishBtn = modal.querySelector("[data-zg-finish]");
    const body = modal.querySelector(".zoom-guide-body");
    let step = 1;

    function render() {
      panels.forEach(p => p.classList.toggle("is-active", +p.dataset.step === step));
      dots.forEach(d => {
        const n = +d.dataset.stepDot;
        d.classList.toggle("is-active", n === step);
        d.classList.toggle("is-done", n < step);
      });
      backBtn.hidden = step === 1;
      nextBtn.hidden = step === total;
      finishBtn.hidden = step !== total;
      // "Skip" only on the optional OTP step (step 2).
      skipBtn.hidden = step !== 2;
      if (body) body.scrollTop = 0;
    }
    function go(n) { step = Math.min(total, Math.max(1, n)); render(); }

    nextBtn && nextBtn.addEventListener("click", () => go(step + 1));
    skipBtn && skipBtn.addEventListener("click", () => go(step + 1));
    backBtn && backBtn.addEventListener("click", () => go(step - 1));
    finishBtn && finishBtn.addEventListener("click", () => closeModal(modal));

    // Clickable stepper circles — jump straight to any step. Keyboard
    // accessible (Enter/Space) since the <li>s carry role="button".
    dots.forEach(d => {
      const target = +d.dataset.stepDot;
      d.addEventListener("click", () => go(target));
      d.addEventListener("keydown", e => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(target); }
      });
    });

    // Reset to step 1 each time the launcher is opened.
    document.querySelectorAll('[data-open-modal="zoom-guide-modal"]').forEach(btn =>
      btn.addEventListener("click", () => { go(1); }));

    // OTP "Retrieve code" buttons (in the wizard AND inline on the meeting
    // detail page) are wired globally by initOtpFetch() below.

    // ── Webmail fallback disclosure (step 2) ──
    const wmWrap = modal.querySelector("[data-zg-webmail]");
    const wmToggle = modal.querySelector("[data-zg-webmail-toggle]");
    if (wmWrap && wmToggle) {
      wmToggle.addEventListener("click", () => {
        const open = wmWrap.classList.toggle("is-open");
        wmToggle.setAttribute("aria-expanded", String(open));
      });
    }

    render();
  })();

  // ── Image lightbox ([data-lightbox] → #zoom-guide-lightbox) ──────
  (function initGuideLightbox() {
    const box = document.getElementById("zoom-guide-lightbox");
    if (!box) return;
    const img = box.querySelector(".zg-lightbox-img");
    const cap = box.querySelector(".zg-lightbox-caption");
    document.querySelectorAll("[data-lightbox]").forEach(el => {
      el.addEventListener("click", () => {
        if (img) { img.src = el.getAttribute("src"); img.alt = el.getAttribute("alt") || ""; }
        if (cap) cap.textContent = el.dataset.lightboxCaption || "";
        openModal("zoom-guide-lightbox");
      });
    });
  })();

  // ── OTP "Retrieve code" buttons ([data-otp-fetch]) ───────────────
  // Shared by the guided wizard (Step 2) and the inline OTP Email section
  // on the meeting detail page, so seasoned users can pull the latest
  // code without opening the wizard. Each button lives inside a
  // [data-otp-widget] that carries the fetch URL and the result/error/
  // code/meta targets.
  (function initOtpFetch() {
    // Zoom is slow to send the passcode email, so a single check usually
    // comes up empty. On click we poll the inbox for up to 3 minutes,
    // every few seconds, until a code lands — showing a spinner the whole
    // time. We stop early on a configuration/login error (retryable:false)
    // since retrying that would never succeed.
    const POLL_MS = 6000;          // gap between checks
    const DEADLINE_MS = 3 * 60 * 1000;  // give up after 3 minutes
    const wait = (ms) => new Promise(r => setTimeout(r, ms));
    document.querySelectorAll("[data-otp-fetch]").forEach(btn => {
      const scope = btn.closest("[data-otp-widget]") || document;
      const fetchUrl = scope.dataset ? scope.dataset.fetchUrl : null;
      if (!fetchUrl) return;
      const result = scope.querySelector("[data-otp-result]");
      const codeEl = scope.querySelector("[data-otp-code]");
      const metaEl = scope.querySelector("[data-otp-meta]");
      const errEl = scope.querySelector("[data-otp-error]");
      const countdownEl = scope.querySelector("[data-otp-countdown]");
      const label = btn.querySelector("[data-otp-fetch-label], .zg-otp-fetch-label");
      const setLabel = (t) => { if (label) label.textContent = t; };

      // Live "expires in m:ss" countdown — Zoom codes die 10 minutes after
      // the email is sent, so the server hands us the seconds remaining at
      // fetch time and we tick it down once a second.
      let countdownTimer = null;
      const stopCountdown = () => {
        if (countdownTimer) { clearInterval(countdownTimer); countdownTimer = null; }
      };
      function startCountdown(seconds) {
        stopCountdown();
        if (!countdownEl || typeof seconds !== "number") return;
        let remaining = Math.max(0, Math.floor(seconds));
        const tick = () => {
          if (remaining <= 0) {
            countdownEl.innerHTML = "<strong>Code expired</strong> — request a new code from Zoom.";
            countdownEl.classList.add("is-expired");
            countdownEl.classList.remove("is-warning");
            countdownEl.hidden = false;
            stopCountdown();
            return;
          }
          const m = Math.floor(remaining / 60);
          const s = String(remaining % 60).padStart(2, "0");
          countdownEl.innerHTML = `Expires in <strong>${m}:${s}</strong>`;
          countdownEl.classList.toggle("is-warning", remaining <= 60);
          countdownEl.classList.remove("is-expired");
          countdownEl.hidden = false;
          remaining -= 1;
        };
        tick();
        countdownTimer = setInterval(tick, 1000);
      }
      // Spinner is injected (not in markup) so all three call sites get it
      // without template edits; CSS reveals it while .is-loading is set.
      const spinner = document.createElement("span");
      spinner.className = "otp-spinner";
      spinner.setAttribute("aria-hidden", "true");
      btn.insertBefore(spinner, btn.firstChild);

      let polling = false;
      btn.addEventListener("click", async () => {
        if (polling) return;
        polling = true;
        const deadline = Date.now() + DEADLINE_MS;
        btn.disabled = true;
        btn.classList.add("is-loading");
        if (result) result.hidden = true;
        if (errEl) { errEl.hidden = true; errEl.textContent = ""; }
        if (countdownEl) { stopCountdown(); countdownEl.hidden = true; }
        setLabel("Checking for code…");
        try {
          while (true) {
            let j;
            try {
              const r = await fetch(fetchUrl, { headers: { "X-Requested-With": "fetch" } });
              j = await r.json();
            } catch (e) {
              j = { ok: false, retryable: true, error: "Network error" };
            }
            if (j.ok) {
              if (codeEl) { codeEl.textContent = j.code; codeEl.dataset.copy = j.code; }
              if (metaEl) metaEl.innerHTML = `Received <strong>${j.sent_at}</strong> · ${j.age_label}`;
              if (result) result.hidden = false;
              startCountdown(j.expires_in_seconds);
              setLabel("Retrieve again");
              break;
            }
            // Hard error (no IMAP, bad login) — retrying won't help.
            if (!j.retryable) {
              if (errEl) { errEl.textContent = j.error || "Could not retrieve a code."; errEl.hidden = false; }
              setLabel("Retrieve code");
              break;
            }
            // Retryable: keep checking until the 3-minute deadline.
            if (Date.now() + POLL_MS >= deadline) {
              if (errEl) {
                errEl.textContent = "No code arrived after 3 minutes. Make sure you triggered the Zoom passcode, then try again.";
                errEl.hidden = false;
              }
              setLabel("Retrieve code");
              break;
            }
            await wait(POLL_MS);
          }
        } finally {
          btn.disabled = false;
          btn.classList.remove("is-loading");
          polling = false;
        }
      });
    });
  })();

  // Clampable text with show-more toggle
  document.querySelectorAll("[data-clampable]").forEach(wrap => {
    const body = wrap.querySelector(".clamp-body");
    const btn = wrap.querySelector("[data-clamp-toggle]");
    if (!body || !btn) return;
    const overflows = body.scrollHeight > body.clientHeight + 1;
    if (!overflows) return;
    btn.hidden = false;
    btn.addEventListener("click", () => {
      const expanded = wrap.classList.toggle("expanded");
      btn.textContent = expanded ? "Show less" : "Show more…";
    });
  });

  // Copy-to-clipboard buttons: <button data-copy-url="/pub/..."> or
  // <button data-copy-text="imap.example.com">
  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(() => true).catch(() => fallbackCopy(text));
    }
    return Promise.resolve(fallbackCopy(text));
  }
  function fallbackCopy(text) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.cssText = "position:fixed;left:-9999px;top:-9999px;opacity:0";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch(e) {}
    document.body.removeChild(ta);
    return ok;
  }
  document.addEventListener("click", e => {
    // data-copy-url copies a full address; data-copy-text, the text as is.
    const btn = e.target.closest("[data-copy-url], [data-copy-text]");
    if (!btn) return;
    e.preventDefault();
    e.stopPropagation();
    const value = btn.hasAttribute("data-copy-text") ? btn.dataset.copyText
      : new URL(btn.dataset.copyUrl, window.location.origin).href;
    copyText(value).then(ok => {
      // Swap only the label, never the button's whole textContent: a
      // copy control inside a row-actions menu is `<svg> + <span>`, and
      // setting textContent on the button would delete the icon and the
      // span for good (the restore below only puts text back). Plain
      // text-only copy buttons have no inner span, so they fall through
      // to the button itself and behave exactly as before.
      const label = btn.querySelector("span") || btn;
      const orig = label.textContent;
      label.textContent = ok ? "Copied!" : "Failed";
      setTimeout(() => { label.textContent = orig; }, 1500);
    });
  });
})();
