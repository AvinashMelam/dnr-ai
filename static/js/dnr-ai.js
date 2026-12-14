(() => {
  "use strict";

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const shell = document.querySelector("[data-app-shell]");
  const sidebar = document.getElementById("student-sidebar");
  const mobileToggle = document.querySelector("[data-sidebar-toggle]");
  const desktopToggle = document.querySelector("[data-sidebar-collapse]");
  const closeButton = document.querySelector("[data-sidebar-close]");
  const overlay = document.querySelector("[data-sidebar-overlay]");
  const mobileQuery = window.matchMedia("(max-width: 1024px)");

  const setMobileSidebar = (open) => {
    if (!shell || !mobileToggle) return;
    shell.classList.toggle("dnr-sidebar-is-open", open);
    mobileToggle.setAttribute("aria-expanded", String(open));
    mobileToggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
    document.body.classList.toggle("dnr-no-scroll", open && mobileQuery.matches);
    if (open && sidebar) sidebar.querySelector("a")?.focus({ preventScroll: true });
  };

  mobileToggle?.addEventListener("click", () => setMobileSidebar(!shell?.classList.contains("dnr-sidebar-is-open")));
  closeButton?.addEventListener("click", () => setMobileSidebar(false));
  overlay?.addEventListener("click", () => setMobileSidebar(false));

  desktopToggle?.addEventListener("click", () => {
    if (!shell) return;
    const collapsed = shell.classList.toggle("dnr-sidebar-is-collapsed");
    desktopToggle.setAttribute("aria-expanded", String(!collapsed));
    desktopToggle.setAttribute("aria-label", collapsed ? "Expand navigation" : "Collapse navigation");
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && shell?.classList.contains("dnr-sidebar-is-open")) {
      setMobileSidebar(false);
      mobileToggle?.focus();
    }
  });
  mobileQuery.addEventListener("change", () => setMobileSidebar(false));

  const publicNavToggle = document.querySelector("[data-public-nav-toggle]");
  const publicNav = document.querySelector("[data-public-nav]");
  const setPublicNav = (open) => {
    if (!publicNavToggle || !publicNav) return;
    publicNav.classList.toggle("is-open", open);
    publicNavToggle.setAttribute("aria-expanded", String(open));
    publicNavToggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
  };
  publicNavToggle?.addEventListener("click", () => setPublicNav(!publicNav?.classList.contains("is-open")));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && publicNav?.classList.contains("is-open")) {
      setPublicNav(false);
      publicNavToggle?.focus();
    }
  });

  document.querySelectorAll("[data-alert-close]").forEach((button) => {
    button.addEventListener("click", () => button.closest(".dnr-alert")?.remove());
  });

  const setVisualValues = () => {
    document.querySelectorAll("[data-progress]").forEach((bar) => {
      const value = Math.min(100, Math.max(0, Number(bar.getAttribute("data-progress")) || 0));
      bar.style.setProperty("--dnr-progress", `${value}%`);
    });
    document.querySelectorAll("[data-score-ring]").forEach((ring) => {
      const value = Math.min(100, Math.max(0, Number(ring.getAttribute("data-score-ring")) || 0));
      ring.style.setProperty("--dnr-score", `${value}%`);
    });
  };
  if (reducedMotion.matches) setVisualValues();
  else window.requestAnimationFrame(() => window.requestAnimationFrame(setVisualValues));

  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.getAttribute("data-password-toggle"));
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.setAttribute("aria-label", show ? "Hide password or API key" : "Show password or API key");
      const icon = button.querySelector("i");
      icon?.classList.toggle("bi-eye", !show);
      icon?.classList.toggle("bi-eye-slash", show);
    });
  });

  document.querySelectorAll("[data-password-match]").forEach((form) => {
    const password = form.querySelector("#id_password");
    const confirmation = form.querySelector("#id_confirm_password");
    const hint = form.querySelector("[data-password-match-hint]");
    const check = () => {
      if (!password || !confirmation) return;
      const matches = !confirmation.value || password.value === confirmation.value;
      confirmation.setCustomValidity(matches ? "" : "Passwords do not match.");
      if (hint) {
        hint.textContent = confirmation.value ? (matches ? "Passwords match." : "Passwords do not match.") : "";
        hint.classList.toggle("is-error", !matches);
      }
    };
    password?.addEventListener("input", check);
    confirmation?.addEventListener("input", check);
    form.addEventListener("submit", (event) => {
      check();
      if (!form.checkValidity()) {
        event.preventDefault();
        form.reportValidity();
      }
    });
  });

  document.querySelectorAll("[data-submit-loading]").forEach((button) => {
    button.closest("form")?.addEventListener("submit", () => {
      const form = button.closest("form");
      if (!form?.checkValidity()) return;
      button.classList.add("is-loading");
      button.setAttribute("aria-disabled", "true");
      const label = button.getAttribute("data-loading-text");
      if (label) button.textContent = label;
    });
  });

  document.querySelectorAll("[data-history-back]").forEach((button) => {
    button.addEventListener("click", () => {
      if (window.history.length > 1) window.history.back();
      else window.location.href = "/";
    });
  });
  document.querySelectorAll("[data-print]").forEach((button) => button.addEventListener("click", () => window.print()));

  // Existing Gemini key verification endpoint; presentation and safe status rendering only.
  const testApiButton = document.getElementById("testApiBtn");
  if (testApiButton) {
    testApiButton.addEventListener("click", async () => {
      const input = document.getElementById("gemini_api_key");
      const status = document.getElementById("apiStatus");
      const csrf = document.querySelector("[name=csrfmiddlewaretoken]");
      const apiKey = input?.value.trim() || "";
      if (!status || !input || !csrf) return;
      status.className = "dnr-api-status";
      if (!apiKey) {
        status.classList.add("is-warning");
        status.textContent = "Please enter an API key first.";
        input.focus();
        return;
      }
      testApiButton.disabled = true;
      testApiButton.classList.add("is-loading");
      const label = testApiButton.querySelector("span");
      if (label) label.textContent = "Checking key…";
      status.textContent = "Verifying key with Google…";
      try {
        const response = await fetch("/test-api-key/", {
          method: "POST",
          headers: { "X-CSRFToken": csrf.value, "Content-Type": "application/x-www-form-urlencoded" },
          body: `api_key=${encodeURIComponent(apiKey)}`,
        });
        const data = await response.json();
        const success = response.ok && data.status === "success";
        status.classList.add(success ? "is-success" : "is-error");
        status.textContent = success ? "Valid Gemini API key." : `Invalid Gemini API key${data.message ? `: ${data.message}` : "."}`;
      } catch (_error) {
        status.classList.add("is-error");
        status.textContent = "The server connection failed. Please try again.";
      } finally {
        testApiButton.disabled = false;
        testApiButton.classList.remove("is-loading");
        if (label) label.textContent = "Test API key";
      }
    });
  }

  // Native Django resume upload with drag/drop, client guidance, and a non-fake loading state.
  const uploadForm = document.getElementById("uploadForm");
  if (uploadForm) {
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("resumeFile");
    const fileBadge = document.getElementById("fileBadge");
    const fileName = document.getElementById("fileNameDisplay");
    const fileSize = document.getElementById("fileSizeDisplay");
    const removeButton = document.getElementById("removeFileBtn");
    const submitButton = document.getElementById("submitBtn");
    const error = document.getElementById("fileError");
    const progress = document.getElementById("progressBar");

    const validateFile = (file) => {
      if (!file) return "Choose a PDF resume to continue.";
      const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
      if (!isPdf) return "Only PDF resumes are supported.";
      if (file.size > 5 * 1024 * 1024) return "Your resume must be 5 MB or smaller.";
      return "";
    };
    const updateFile = () => {
      const file = fileInput?.files?.[0];
      const problem = validateFile(file);
      if (error) error.textContent = file ? problem : "";
      if (dropzone) dropzone.hidden = Boolean(file && !problem);
      if (fileBadge) fileBadge.hidden = !file || Boolean(problem);
      if (file && !problem) {
        if (fileName) fileName.textContent = file.name;
        if (fileSize) fileSize.textContent = `${(file.size / 1024 / 1024).toFixed(2)} MB · PDF document`;
      }
      if (submitButton) submitButton.disabled = !file || Boolean(problem);
    };
    ["dragenter", "dragover"].forEach((name) => dropzone?.addEventListener(name, (event) => {
      event.preventDefault();
      dropzone.classList.add("is-dragover");
    }));
    ["dragleave", "drop"].forEach((name) => dropzone?.addEventListener(name, (event) => {
      event.preventDefault();
      dropzone.classList.remove("is-dragover");
    }));
    dropzone?.addEventListener("drop", (event) => {
      const files = event.dataTransfer?.files;
      if (files?.length && fileInput) {
        fileInput.files = files;
        updateFile();
      }
    });
    fileInput?.addEventListener("change", updateFile);
    removeButton?.addEventListener("click", () => {
      if (fileInput) fileInput.value = "";
      if (progress) progress.hidden = true;
      updateFile();
      fileInput?.focus();
    });
    uploadForm.addEventListener("submit", (event) => {
      updateFile();
      if (!uploadForm.checkValidity() || validateFile(fileInput?.files?.[0])) {
        event.preventDefault();
        uploadForm.reportValidity();
        return;
      }
      if (progress) progress.hidden = false;
      if (submitButton) {
        submitButton.classList.add("is-loading");
        submitButton.setAttribute("aria-disabled", "true");
        const label = submitButton.querySelector("span");
        if (label) label.textContent = "Uploading resume…";
      }
    });
  }

  // Accessible analysis tabs with keyboard navigation.
  document.querySelectorAll("[data-tabs]").forEach((tabGroup) => {
    const tabs = Array.from(tabGroup.querySelectorAll("[role=tab]"));
    const activate = (tab, focus = false) => {
      tabs.forEach((item) => {
        const active = item === tab;
        item.classList.toggle("is-active", active);
        item.setAttribute("aria-selected", String(active));
        item.tabIndex = active ? 0 : -1;
        const panel = document.getElementById(item.getAttribute("aria-controls"));
        if (panel) panel.hidden = !active;
      });
      if (focus) tab.focus();
    };
    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => activate(tab));
      tab.addEventListener("keydown", (event) => {
        let next = index;
        if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
        else if (event.key === "ArrowLeft") next = (index - 1 + tabs.length) % tabs.length;
        else if (event.key === "Home") next = 0;
        else if (event.key === "End") next = tabs.length - 1;
        else return;
        event.preventDefault();
        activate(tabs[next], true);
      });
    });
  });

  const loadingOverlay = document.getElementById("loadingOverlay");
  const loadingText = document.getElementById("loadingText");
  let loadingTimer;
  const messages = ["Extracting resume…", "Detecting skills…", "Matching ATS keywords…", "Calculating scores…", "Identifying job roles…", "Generating career advice…", "Preparing report…"];
  document.querySelectorAll("[data-analyze-resume]").forEach((link) => {
    link.addEventListener("click", () => {
      if (!loadingOverlay) return;
      loadingOverlay.hidden = false;
      document.body.classList.add("dnr-no-scroll");
      link.classList.add("is-loading");
      let index = 0;
      window.clearInterval(loadingTimer);
      loadingTimer = window.setInterval(() => {
        index = (index + 1) % messages.length;
        if (loadingText) loadingText.textContent = messages[index];
      }, 1500);
    });
  });
  window.addEventListener("pageshow", () => {
    if (loadingOverlay) loadingOverlay.hidden = true;
    document.body.classList.remove("dnr-no-scroll");
    window.clearInterval(loadingTimer);
  });

  // Existing AI endpoint. All remote content is inserted as text, never executable HTML.
  const chatForm = document.querySelector("[data-chat-form]");
  if (chatForm) {
    const turns = [];
    const chatBox = document.getElementById("chatBox");
    const question = document.getElementById("question");
    const sendButton = chatForm.querySelector("button[type=submit]");
    let started = false;
    const message = (kind, text) => {
      const article = document.createElement("article");
      article.className = `dnr-chat-message is-${kind}`;
      const avatar = document.createElement("span");
      avatar.className = "dnr-message-avatar";
      avatar.innerHTML = kind === "ai" ? '<i class="bi bi-stars" aria-hidden="true"></i>' : '<i class="bi bi-person" aria-hidden="true"></i>';
      const content = document.createElement("div");
      const label = document.createElement("strong");
      label.textContent = kind === "ai" ? "AI career coach" : "You";
      const paragraph = document.createElement("p");
      paragraph.textContent = text;
      content.append(label, paragraph);
      article.append(avatar, content);
      return article;
    };
    const thinking = () => {
      const article = message("ai", "");
      article.classList.add("is-thinking");
      const paragraph = article.querySelector("p");
      paragraph.innerHTML = '<span></span><span></span><span></span><span class="dnr-sr-only">AI is thinking</span>';
      return article;
    };
    const scroll = () => { if (chatBox) chatBox.scrollTop = chatBox.scrollHeight; };
    document.querySelectorAll("[data-chat-prompt]").forEach((button) => {
      button.addEventListener("click", () => {
        if (!question) return;
        question.value = button.getAttribute("data-chat-prompt") || "";
        question.focus();
      });
    });
    question?.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        chatForm.requestSubmit();
      }
    });
    chatForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const value = question?.value.trim() || "";
      if (!value || !chatBox || !question || sendButton?.disabled) return;
      if (!started) { chatBox.replaceChildren(); started = true; }
      chatBox.append(message("user", value));
      question.value = "";
      const pending = thinking();
      chatBox.append(pending);
      if (sendButton) sendButton.disabled = true;
      scroll();
      try {
        const csrf = chatForm.querySelector("[name=csrfmiddlewaretoken]")?.value || "";
        const response = await fetch(chatForm.getAttribute("data-endpoint"), {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
          body: JSON.stringify({ question: value, history: turns.slice(-4) }),
        });
        const data = await response.json();
        if (!response.ok || !data.answer) throw new Error("AI response unavailable");
        const answer = message("ai", data.answer);
        turns.push([value, data.answer.slice(0, 2000)]);
        pending.replaceWith(answer);
      } catch (_error) {
        const failure = message("ai", "Something went wrong while contacting the AI service. Please try again.");
        failure.classList.add("is-error");
        pending.replaceWith(failure);
      } finally {
        if (sendButton) sendButton.disabled = false;
        question.focus();
        scroll();
      }
    });
  }

  // Subtle pointer response is restricted to decorative hero elements on precise pointers.
  if (window.matchMedia("(pointer: fine)").matches && !reducedMotion.matches) {
    document.querySelectorAll("[data-pointer-scene]").forEach((scene) => {
      let frame;
      scene.addEventListener("pointermove", (event) => {
        const bounds = scene.getBoundingClientRect();
        const x = (event.clientX - bounds.left) / bounds.width - 0.5;
        const y = (event.clientY - bounds.top) / bounds.height - 0.5;
        window.cancelAnimationFrame(frame);
        frame = window.requestAnimationFrame(() => {
          scene.querySelectorAll("[data-pointer-depth]").forEach((item) => {
            const depth = Number(item.getAttribute("data-pointer-depth")) || 0;
            item.style.transform = `translate3d(${x * depth}px, ${y * depth}px, 0)`;
          });
        });
      });
      scene.addEventListener("pointerleave", () => scene.querySelectorAll("[data-pointer-depth]").forEach((item) => { item.style.transform = ""; }));
    });
  }

  const readJson = (id) => {
    const element = document.getElementById(id);
    if (!element) return [];
    try { return JSON.parse(element.textContent); } catch (_error) { return []; }
  };
  const emptyChart = (container, text) => {
    container.replaceChildren();
    const empty = document.createElement("div");
    empty.className = "dnr-empty-compact";
    const copy = document.createElement("p");
    copy.textContent = text;
    empty.append(copy);
    container.append(empty);
  };

  const branchChart = document.querySelector("[data-branch-chart]");
  if (branchChart) {
    const labels = readJson("distribution-labels");
    const values = readJson("branch-data");
    if (!labels.length || labels.length !== values.length) emptyChart(branchChart, "No branch distribution data is available.");
    else {
      branchChart.replaceChildren();
      const max = Math.max(...values.map(Number), 1);
      labels.forEach((label, index) => {
        const row = document.createElement("div");
        row.className = "dnr-horizontal-bar-row";
        const heading = document.createElement("div");
        const name = document.createElement("strong");
        name.textContent = label;
        const value = document.createElement("span");
        value.textContent = `${values[index]} students`;
        heading.append(name, value);
        const track = document.createElement("div");
        track.className = "dnr-chart-track";
        const fill = document.createElement("span");
        fill.style.width = `${Math.max(2, Number(values[index]) / max * 100)}%`;
        track.append(fill);
        row.append(heading, track);
        branchChart.append(row);
      });
    }
  }

  const qualityChart = document.querySelector("[data-quality-chart]");
  if (qualityChart) {
    const labels = readJson("quality-labels");
    const values = readJson("quality-data").map(Number);
    const total = values.reduce((sum, value) => sum + (Number.isFinite(value) ? value : 0), 0);
    if (!labels.length || labels.length !== values.length || total <= 0) emptyChart(qualityChart, "No resume quality distribution is available.");
    else {
      qualityChart.replaceChildren();
      const colors = ["var(--dnr-mint)", "var(--dnr-primary)", "var(--dnr-amber)", "var(--dnr-danger)", "var(--dnr-ai-violet)"];
      const donut = document.createElement("div");
      donut.className = "dnr-quality-donut";
      let cursor = 0;
      const segments = values.map((value, index) => {
        const start = cursor;
        cursor += value / total * 100;
        return `${colors[index % colors.length]} ${start}% ${cursor}%`;
      });
      donut.style.background = `conic-gradient(${segments.join(",")})`;
      const center = document.createElement("div");
      const strong = document.createElement("strong");
      strong.textContent = String(total);
      const caption = document.createElement("span");
      caption.textContent = "resumes";
      center.append(strong, caption);
      donut.append(center);
      const legend = document.createElement("div");
      legend.className = "dnr-quality-legend";
      labels.forEach((label, index) => {
        const item = document.createElement("div");
        const dot = document.createElement("span");
        dot.style.background = colors[index % colors.length];
        const name = document.createElement("span");
        name.textContent = label;
        const value = document.createElement("strong");
        value.textContent = `${Math.round(values[index] / total * 100)}%`;
        item.append(dot, name, value);
        legend.append(item);
      });
      const wrapper = document.createElement("div");
      wrapper.className = "dnr-quality-chart-layout";
      wrapper.append(donut, legend);
      qualityChart.append(wrapper);
    }
  }

  const performanceChart = document.querySelector("[data-branch-performance-chart]");
  if (performanceChart) {
    const labels = readJson("branch-labels");
    const series = [
      { name: "ATS", values: readJson("branch-ats"), color: "var(--dnr-primary)" },
      { name: "Technical", values: readJson("branch-technical"), color: "var(--dnr-mint)" },
      { name: "Job match", values: readJson("branch-job"), color: "var(--dnr-ai-violet)" },
      { name: "Interview", values: readJson("branch-interview"), color: "var(--dnr-amber)" },
    ];
    if (!labels.length) emptyChart(performanceChart, "No branch performance comparison is available.");
    else {
      performanceChart.replaceChildren();
      const grid = document.createElement("div");
      grid.className = "dnr-performance-grid";
      labels.forEach((label, branchIndex) => {
        const card = document.createElement("section");
        card.className = "dnr-performance-branch";
        const title = document.createElement("h3");
        title.textContent = label;
        card.append(title);
        series.forEach((metric) => {
          const value = Math.min(100, Math.max(0, Number(metric.values[branchIndex]) || 0));
          const row = document.createElement("div");
          row.className = "dnr-performance-row";
          const name = document.createElement("span");
          name.textContent = metric.name;
          const track = document.createElement("div");
          track.className = "dnr-chart-track";
          const fill = document.createElement("span");
          fill.style.width = `${value}%`;
          fill.style.background = metric.color;
          track.append(fill);
          const score = document.createElement("strong");
          score.textContent = `${Math.round(value)}%`;
          row.append(name, track, score);
          card.append(row);
        });
        grid.append(card);
      });
      performanceChart.append(grid);
    }
  }
})();
