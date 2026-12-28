// SPDX-License-Identifier: AGPL-3.0-or-later
// The guided tour of the marathon edition's admin, from the Need help? dialog
// (window.tspTour.start()).

(function () {
  "use strict";

  const STEPS = [
    {
      title: "Welcome",
      content: "This is where you run your marathon website: the marathons, the groups that post them, and how it all looks.",
      position: "center",
    },
    {
      target: '.sidebar nav a[href="/tspro/marathons"]',
      title: "Overview",
      content: "What is coming up, who is waiting for an answer from you, and how many people visit.",
      position: "right",
    },
    {
      target: '.sidebar nav a[href="/tspro/marathons/list"]',
      title: "Marathons",
      content: "Every marathon, by date. Add one yourself, or change one a group posted.",
      position: "right",
    },
    {
      target: '.sidebar nav a[href="/tspro/marathons/groups"]',
      title: "Groups",
      content: "The groups that post marathons. Open one to see its own.",
      position: "right",
    },
    {
      target: '.sidebar nav a[href="/tspro/marathons/accounts"]',
      title: "Accounts",
      content: "Groups ask for an account here. Approve them, or let them open one on their own.",
      position: "right",
    },
    {
      target: '.sidebar nav a[href="/tspro/marathons/claims"]',
      title: "Claims",
      content: "When a group says a marathon you posted is its own, you answer here. You can also accept claims automatically.",
      position: "right",
    },
    {
      target: '.sidebar nav a[href="/tspro/marathons/design"]',
      title: "Design & branding",
      content: "The website's colors, fonts, name and logo.",
      position: "right",
    },
    {
      target: '.sidebar .side-dock a[target="_blank"]',
      title: "The public website",
      content: "Opens the website as visitors see it. The dot is green while it is live.",
      position: "right",
    },
    {
      target: '.sidebar .user-card [data-open-modal="settings-modal"]',
      title: "Settings",
      content: "Users, email, backups and light or dark. Need help? is in its list, with this tour.",
      position: "right",
    },
    {
      title: "That's all",
      content: "Watch the tour again whenever you like: Settings, Need help?",
      position: "center",
    },
  ];

  function Tour(steps) {
    this.steps = steps;
    this.i = 0;
    this.mobileDrawerOpened = false;
  }

  Tour.prototype.start = function () {
    if (this.overlay) return; // already running
    this.build();
    this.show(0);
  };

  Tour.prototype.build = function () {
    const el = document.createElement("div");
    el.className = "tour-overlay";
    el.innerHTML =
      '<div class="tour-hole" hidden></div>' +
      '<div class="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-title">' +
        '<div class="tour-card-head">' +
          '<div class="tour-step-count"></div>' +
          '<button type="button" class="tour-close" aria-label="Close tour">&times;</button>' +
        '</div>' +
        '<h3 class="tour-title" id="tour-title"></h3>' +
        '<p class="tour-content"></p>' +
        '<div class="tour-progress" aria-hidden="true"></div>' +
        '<div class="tour-actions">' +
          '<button type="button" class="btn tour-prev">Back</button>' +
          '<button type="button" class="btn tour-skip">Skip</button>' +
          '<button type="button" class="btn btn-primary tour-next">Next</button>' +
        '</div>' +
      '</div>';
    document.body.appendChild(el);
    this.overlay = el;
    this.hole = el.querySelector(".tour-hole");
    this.card = el.querySelector(".tour-card");
    this.titleEl = el.querySelector(".tour-title");
    this.contentEl = el.querySelector(".tour-content");
    this.countEl = el.querySelector(".tour-step-count");
    this.progressEl = el.querySelector(".tour-progress");
    this.prevBtn = el.querySelector(".tour-prev");
    this.nextBtn = el.querySelector(".tour-next");
    this.skipBtn = el.querySelector(".tour-skip");
    this.closeBtn = el.querySelector(".tour-close");

    // Progress dots
    for (let j = 0; j < this.steps.length; j++) {
      const d = document.createElement("span");
      d.className = "tour-dot";
      this.progressEl.appendChild(d);
    }

    const self = this;
    this.prevBtn.addEventListener("click", function () { self.show(self.i - 1); });
    this.nextBtn.addEventListener("click", function () {
      if (self.i < self.steps.length - 1) self.show(self.i + 1);
      else self.finish();
    });
    this.skipBtn.addEventListener("click", function () { self.finish(); });
    this.closeBtn.addEventListener("click", function () { self.finish(); });

    this.keyHandler = function (e) {
      if (e.key === "Escape") self.finish();
      else if (e.key === "ArrowRight" || e.key === "Enter") self.nextBtn.click();
      else if (e.key === "ArrowLeft") self.prevBtn.click();
    };
    document.addEventListener("keydown", this.keyHandler);

    this.resizeHandler = function () { self.show(self.i); };
    window.addEventListener("resize", this.resizeHandler);
  };

  Tour.prototype.show = function (i) {
    if (i < 0 || i >= this.steps.length) return;
    this.i = i;
    const step = this.steps[i];
    this.titleEl.textContent = step.title;
    this.contentEl.textContent = step.content;
    this.countEl.textContent = (i + 1) + " of " + this.steps.length;
    this.prevBtn.disabled = (i === 0);
    this.nextBtn.textContent = (i === this.steps.length - 1) ? "Finish" : "Next";

    const dots = this.progressEl.querySelectorAll(".tour-dot");
    dots.forEach(function (d, j) {
      d.classList.toggle("active", j === i);
      d.classList.toggle("done", j < i);
    });

    // Mobile: ensure sidebar drawer is open if the step targets a sidebar link
    if (step.target && step.target.indexOf(".sidebar") === 0) {
      this.ensureSidebarOpen();
    }

    const target = step.target ? document.querySelector(step.target) : null;
    if (target && target.offsetParent !== null) {
      const rect = target.getBoundingClientRect();
      this.positionHole(rect);
      this.positionCard(rect, step.position || "right");
    } else {
      this.hole.hidden = true;
      this.centerCard();
    }
  };

  Tour.prototype.ensureSidebarOpen = function () {
    const side = document.querySelector(".sidebar");
    if (side && window.innerWidth <= 900 && !side.classList.contains("open")) {
      side.classList.add("open");
      this.mobileDrawerOpened = true;
    }
  };

  Tour.prototype.positionHole = function (rect) {
    const pad = 6;
    this.hole.hidden = false;
    this.hole.style.left = (rect.left - pad) + "px";
    this.hole.style.top = (rect.top - pad) + "px";
    this.hole.style.width = (rect.width + pad * 2) + "px";
    this.hole.style.height = (rect.height + pad * 2) + "px";
  };

  Tour.prototype.positionCard = function (rect, position) {
    const pad = 20;
    const cardW = Math.min(360, window.innerWidth - 32);
    const cardH = this.card.offsetHeight || 220;
    this.card.style.width = cardW + "px";
    let left, top;
    switch (position) {
      case "right":
        left = rect.right + pad;
        top = rect.top + rect.height / 2 - cardH / 2;
        break;
      case "left":
        left = rect.left - cardW - pad;
        top = rect.top + rect.height / 2 - cardH / 2;
        break;
      case "top":
        left = rect.left + rect.width / 2 - cardW / 2;
        top = rect.top - cardH - pad;
        break;
      case "bottom":
        left = rect.left + rect.width / 2 - cardW / 2;
        top = rect.bottom + pad;
        break;
      default:
        this.centerCard();
        return;
    }
    // If the preferred side overflows the viewport, flip or clamp.
    if (left + cardW > window.innerWidth - 12) left = window.innerWidth - cardW - 12;
    if (left < 12) left = 12;
    if (top + cardH > window.innerHeight - 12) top = window.innerHeight - cardH - 12;
    if (top < 12) top = 12;
    this.card.style.left = left + "px";
    this.card.style.top = top + "px";
    this.card.style.transform = "none";
  };

  Tour.prototype.centerCard = function () {
    this.card.style.width = Math.min(420, window.innerWidth - 32) + "px";
    this.card.style.left = "50%";
    this.card.style.top = "50%";
    this.card.style.transform = "translate(-50%, -50%)";
  };

  Tour.prototype.finish = function () {
    this.teardown();
  };

  Tour.prototype.teardown = function () {
    if (!this.overlay) return;
    if (this.mobileDrawerOpened) {
      const side = document.querySelector(".sidebar");
      if (side) side.classList.remove("open");
      this.mobileDrawerOpened = false;
    }
    document.removeEventListener("keydown", this.keyHandler);
    window.removeEventListener("resize", this.resizeHandler);
    this.overlay.remove();
    this.overlay = null;
  };

  const tour = new Tour(STEPS);
  window.tspTour = {
    start: function () { tour.i = 0; tour.mobileDrawerOpened = false; tour.start(); },
  };
})();
