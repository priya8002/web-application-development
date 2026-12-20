(() => {
  "use strict";

  const LIMITS = window.APP_LIMITS || { bioMax: 2600, headlineMax: 220 };
  const STORAGE_SAVED_KEY = "li_bio_gen_saved_v1";
  const STORAGE_THEME_KEY = "li_bio_gen_theme_v1";
  const FOLD_CHARS = 260;

  const state = {
    skills: [],
    presets: [],
    bios: [],
    headlines: [],
    activeBioIdx: 0,
    activeHeadlineIdx: 0,
    previewExpanded: false,
    originalTexts: {},
    lastContext: { name: "", role: "", industry: "", skills: [], keywords: [] },
    saved: [],
  };

  // DOM helpers
  const $ = (id) => document.getElementById(id);

  const el = {
    form: $("bioForm"),
    nameInput: $("nameInput"),
    roleInput: $("roleInput"),
    industryInput: $("industryInput"),
    stageSelect: $("stageSelect"),
    skillEntry: $("skillEntry"),
    skillsChips: $("skillsChips"),
    skillsWrap: $("skillsWrap"),
    achievementsInput: $("achievementsInput"),
    passionInput: $("passionInput"),
    toneSelect: $("toneSelect"),
    formatSelect: $("formatSelect"),
    lengthSelect: $("lengthSelect"),
    audienceSelect: $("audienceSelect"),
    ctaSelect: $("ctaSelect"),
    customCtaField: $("customCtaField"),
    customCtaInput: $("customCtaInput"),
    keywordsInput: $("keywordsInput"),
    generateBtn: $("generateBtn"),
    generateBtnLabel: $("generateBtnLabel"),
    btnSpinner: document.querySelector(".btn-spinner"),
    resetFormBtn: $("resetFormBtn"),
    formErrorBanner: $("formErrorBanner"),
    presetButtons: $("presetButtons"),
    engineLabel: $("engineLabel"),
    fallbackNote: $("fallbackNote"),
    emptyState: $("emptyState"),
    tryExampleBtn: $("tryExampleBtn"),
    resultsContent: $("resultsContent"),
    resultsSubtitle: $("resultsSubtitle"),
    variantTabs: $("variantTabs"),
    viewEditorBtn: $("viewEditorBtn"),
    viewPreviewBtn: $("viewPreviewBtn"),
    editorView: $("editorView"),
    previewView: $("previewView"),
    bioEditor: $("bioEditor"),
    charStats: $("charStats"),
    charProgressFill: $("charProgressFill"),
    scoreBadge: $("scoreBadge"),
    scoreGrade: $("scoreGrade"),
    scoreTips: $("scoreTips"),
    scoreTipsList: $("scoreTipsList"),
    restoreBtn: $("restoreBtn"),
    saveBioBtn: $("saveBioBtn"),
    downloadBtn: $("downloadBtn"),
    copyBioBtn: $("copyBioBtn"),
    headlinesList: $("headlinesList"),
    liAvatar: $("liAvatar"),
    liName: $("liName"),
    liHeadline: $("liHeadline"),
    liMeta: $("liMeta"),
    liAboutText: $("liAboutText"),
    toggleFoldBtn: $("toggleFoldBtn"),
    savedDrawerBtn: $("savedDrawerBtn"),
    savedCount: $("savedCount"),
    savedPanel: $("savedPanel"),
    closeSavedBtn: $("closeSavedBtn"),
    savedList: $("savedList"),
    themeToggle: $("themeToggle"),
    themeIcon: $("themeIcon"),
    toast: $("toast"),
  };

  let toastTimer = null;
  let scoreTimer = null;

  function showToast(message) {
    el.toast.textContent = message;
    el.toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.toast.classList.add("hidden"), 2400);
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  // Theme
  function initTheme() {
    const savedTheme = localStorage.getItem(STORAGE_THEME_KEY) || "light";
    applyTheme(savedTheme);
    el.themeToggle.addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem(STORAGE_THEME_KEY, next);
    });
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    el.themeIcon.textContent = theme === "dark" ? "☀️" : "🌙";
  }

  // Saved bios storage
  function loadSaved() {
    try {
      const raw = localStorage.getItem(STORAGE_SAVED_KEY);
      state.saved = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(state.saved)) state.saved = [];
    } catch {
      state.saved = [];
    }
    renderSavedCount();
  }

  function persistSaved() {
    localStorage.setItem(STORAGE_SAVED_KEY, JSON.stringify(state.saved.slice(0, 25)));
    renderSavedCount();
    renderSavedList();
  }

  function renderSavedCount() {
    el.savedCount.textContent = String(state.saved.length);
  }

  function renderSavedList() {
    if (!state.saved.length) {
      el.savedList.innerHTML =
        '<p style="color: var(--text-soft); font-size: 0.85rem;">No saved bios yet. Click <strong>☆ Save</strong> on any draft to keep it here.</p>';
      return;
    }

    el.savedList.innerHTML = state.saved
      .map(
        (item) => `
      <div class="saved-card" data-id="${escapeHtml(item.id)}">
        <div class="saved-card-head">
          <span class="saved-card-title">${escapeHtml(item.role || "LinkedIn Bio")}</span>
          <span class="saved-card-meta">${escapeHtml(item.dateLabel || "")}</span>
        </div>
        <p class="saved-card-preview">${escapeHtml(item.text)}</p>
        <div class="saved-card-actions">
          <button type="button" class="btn btn-secondary btn-sm js-saved-copy">Copy</button>
          <button type="button" class="btn btn-ghost btn-sm js-saved-load">Load</button>
          <button type="button" class="btn btn-ghost btn-sm js-saved-del">Delete</button>
        </div>
      </div>`
      )
      .join("");

    el.savedList.querySelectorAll(".saved-card").forEach((card) => {
      const id = card.dataset.id;
      const entry = state.saved.find((s) => s.id === id);
      if (!entry) return;

      card.querySelector(".js-saved-copy").addEventListener("click", () => copyText(entry.text, "Saved bio copied!"));
      card.querySelector(".js-saved-load").addEventListener("click", () => {
        if (!state.bios.length) {
          state.bios = [
            { id: "bio-loaded", title: entry.title || "Saved Draft", badge: "Saved", text: entry.text, score: entry.score || { total: 80, grade: "Strong", tips: [] } },
          ];
          state.headlines = entry.headline
            ? [{ id: "h-loaded", label: "Saved Headline", text: entry.headline, char_count: entry.headline.length }]
            : [];
          state.originalTexts = { 0: entry.text };
          el.emptyState.classList.add("hidden");
          el.resultsContent.classList.remove("hidden");
        } else {
          state.bios[state.activeBioIdx].text = entry.text;
        }
        renderVariantTabs();
        syncActiveBioUI();
        renderHeadlines();
        toggleSavedDrawer(false);
        showToast("Loaded saved draft into editor.");
      });
      card.querySelector(".js-saved-del").addEventListener("click", () => {
        state.saved = state.saved.filter((s) => s.id !== id);
        persistSaved();
        showToast("Removed from saved bios.");
      });
    });
  }

  function toggleSavedDrawer(open) {
    el.savedPanel.classList.toggle("hidden", !open);
    el.savedDrawerBtn.setAttribute("aria-expanded", String(open));
    if (open) renderSavedList();
  }

  // Skills chips
  function addSkill(raw) {
    const parts = raw
      .split(/[,;]+/)
      .map((p) => p.trim())
      .filter(Boolean);
    let added = false;
    for (const part of parts) {
      if (state.skills.length >= 12) break;
      if (!state.skills.some((s) => s.toLowerCase() === part.toLowerCase())) {
        state.skills.push(part.slice(0, 50));
        added = true;
      }
    }
    if (added) renderSkills();
  }

  function renderSkills() {
    el.skillsChips.innerHTML = state.skills
      .map(
        (skill, i) => `
      <span class="chip">${escapeHtml(skill)}
        <button type="button" data-idx="${i}" aria-label="Remove ${escapeHtml(skill)}">×</button>
      </span>`
      )
      .join("");

    el.skillsChips.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.skills.splice(Number(btn.dataset.idx), 1);
        renderSkills();
      });
    });
  }

  // Fetch engine status & presets
  async function loadHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error("health failed");
      const data = await res.json();
      el.engineLabel.textContent = data.engine?.label || "Built-in Smart Engine";
    } catch {
      el.engineLabel.textContent = "Offline / Local";
    }
  }

  async function loadPresets() {
    try {
      const res = await fetch("/api/presets");
      if (!res.ok) return;
      const data = await res.json();
      state.presets = data.presets || [];
      el.presetButtons.innerHTML = state.presets
        .map(
          (p) => `<button type="button" class="preset-chip" data-preset="${escapeHtml(p.id)}">${escapeHtml(p.label)}</button>`
        )
        .join("");
      el.presetButtons.querySelectorAll(".preset-chip").forEach((btn) => {
        btn.addEventListener("click", () => {
          const preset = state.presets.find((p) => p.id === btn.dataset.preset);
          if (preset) applyPreset(preset.data, true);
        });
      });
    } catch {
      // Non-blocking
    }
  }

  function applyPreset(data, autoGenerate = false) {
    clearErrors();
    el.nameInput.value = data.name || "";
    el.roleInput.value = data.role || "";
    el.industryInput.value = data.industry || "";
    el.stageSelect.value = data.stage || "mid";
    state.skills = Array.isArray(data.skills) ? [...data.skills] : [];
    renderSkills();
    el.achievementsInput.value = Array.isArray(data.achievements) ? data.achievements.join("\n") : "";
    el.passionInput.value = data.passion || "";
    el.toneSelect.value = data.tone || "professional";
    el.formatSelect.value = data.format || "balanced";
    el.lengthSelect.value = data.length || "medium";
    el.audienceSelect.value = data.audience || "recruiters";
    el.ctaSelect.value = data.cta_type || "open_to_roles";
    el.customCtaInput.value = data.custom_cta || "";
    toggleCustomCta();
    el.keywordsInput.value = Array.isArray(data.keywords) ? data.keywords.join(", ") : "";

    const persRadio = el.form.querySelector(`input[name="perspective"][value="${data.perspective || "first"}"]`);
    if (persRadio) persRadio.checked = true;
    const emojiRadio = el.form.querySelector(`input[name="emoji_level"][value="${data.emoji_level || "subtle"}"]`);
    if (emojiRadio) emojiRadio.checked = true;

    if (autoGenerate) {
      el.form.requestSubmit();
    }
  }

  function toggleCustomCta() {
    const isCustom = el.ctaSelect.value === "custom";
    el.customCtaField.classList.toggle("hidden", !isCustom);
  }

  // Validation errors
  function clearErrors() {
    el.formErrorBanner.classList.add("hidden");
    el.formErrorBanner.textContent = "";
    ["role", "industry", "custom_cta"].forEach((field) => {
      const errEl = $(`err-${field}`);
      if (errEl) errEl.textContent = "";
    });
    el.roleInput.classList.remove("input-error");
    el.industryInput.classList.remove("input-error");
    el.customCtaInput.classList.remove("input-error");
  }

  function showFieldErrors(errors) {
    let firstInvalid = null;
    if (errors.form) {
      el.formErrorBanner.textContent = errors.form;
      el.formErrorBanner.classList.remove("hidden");
    }
    for (const [key, msg] of Object.entries(errors)) {
      if (key === "form") continue;
      const errEl = $(`err-${key}`);
      if (errEl) errEl.textContent = msg;
      const inputEl = key === "role" ? el.roleInput : key === "industry" ? el.industryInput : key === "custom_cta" ? el.customCtaInput : null;
      if (inputEl) {
        inputEl.classList.add("input-error");
        if (!firstInvalid) firstInvalid = inputEl;
      }
    }
    if (firstInvalid) firstInvalid.focus();
  }

  function collectPayload() {
    if (el.skillEntry.value.trim()) {
      addSkill(el.skillEntry.value);
      el.skillEntry.value = "";
    }
    return {
      name: el.nameInput.value.trim(),
      role: el.roleInput.value.trim(),
      industry: el.industryInput.value.trim(),
      stage: el.stageSelect.value,
      skills: state.skills,
      achievements: el.achievementsInput.value.trim(),
      passion: el.passionInput.value.trim(),
      tone: el.toneSelect.value,
      format: el.formatSelect.value,
      length: el.lengthSelect.value,
      audience: el.audienceSelect.value,
      perspective: el.form.querySelector('input[name="perspective"]:checked')?.value || "first",
      emoji_level: el.form.querySelector('input[name="emoji_level"]:checked')?.value || "subtle",
      cta_type: el.ctaSelect.value,
      custom_cta: el.customCtaInput.value.trim(),
      keywords: el.keywordsInput.value.trim(),
    };
  }

  function setLoading(loading) {
    el.generateBtn.disabled = loading;
    el.btnSpinner.classList.toggle("hidden", !loading);
    el.generateBtnLabel.textContent = loading ? "Generating variations…" : "Generate LinkedIn Bios";
  }

  async function handleGenerate(event) {
    event.preventDefault();
    clearErrors();

    const payload = collectPayload();
    const clientErrors = {};
    if (payload.role.length < 2) clientErrors.role = "Please enter your current or target role (at least 2 characters).";
    if (payload.industry.length < 2) clientErrors.industry = "Please enter your industry or domain.";
    if (payload.cta_type === "custom" && !payload.custom_cta) clientErrors.custom_cta = "Please enter your custom call-to-action.";

    if (Object.keys(clientErrors).length) {
      showFieldErrors(clientErrors);
      return;
    }

    setLoading(true);
    el.fallbackNote.classList.add("hidden");

    try {
      const res = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();

      if (!res.ok) {
        if (data.field_errors) {
          showFieldErrors(data.field_errors);
        } else {
          showFieldErrors({ form: data.error || "Could not generate bios. Please try again." });
        }
        return;
      }

      state.bios = data.bios || [];
      state.headlines = data.headlines || [];
      state.activeBioIdx = 0;
      state.activeHeadlineIdx = 0;
      state.previewExpanded = false;
      state.originalTexts = {};
      state.bios.forEach((b, i) => {
        state.originalTexts[i] = b.text;
      });
      state.lastContext = {
        name: payload.name,
        role: payload.role,
        industry: payload.industry,
        skills: [...payload.skills],
        keywords: payload.keywords ? payload.keywords.split(/[,;]+/).map((k) => k.trim()).filter(Boolean) : [],
      };

      el.resultsSubtitle.textContent = `Generated with ${data.engine_label || "Built-in Smart Engine"} · Click any tab to compare or edit.`;
      if (data.note) {
        el.fallbackNote.textContent = data.note;
        el.fallbackNote.classList.remove("hidden");
      }

      el.emptyState.classList.add("hidden");
      el.resultsContent.classList.remove("hidden");
      renderVariantTabs();
      syncActiveBioUI();
      renderHeadlines();
      showToast("Generated 3 LinkedIn bios & headlines!");
    } catch {
      showFieldErrors({ form: "Network error while generating bios. Please make sure the server is running and try again." });
    } finally {
      setLoading(false);
    }
  }

  function renderVariantTabs() {
    el.variantTabs.innerHTML = state.bios
      .map(
        (b, i) => `
      <button type="button" class="variant-tab ${i === state.activeBioIdx ? "active" : ""}" role="tab" aria-selected="${i === state.activeBioIdx}" data-idx="${i}">
        <span class="variant-tab-title">${escapeHtml(b.title)}</span>
        <span class="variant-tab-badge">${escapeHtml(b.badge)}</span>
      </button>`
      )
      .join("");

    el.variantTabs.querySelectorAll(".variant-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeBioIdx = Number(btn.dataset.idx);
        state.previewExpanded = false;
        renderVariantTabs();
        syncActiveBioUI();
      });
    });
  }

  function updateMetricsUI(text) {
    const chars = text.length;
    const words = text.trim() ? text.trim().split(/\s+/).length : 0;
    const readSec = Math.max(1, Math.round(words / 3.3));
    el.charStats.textContent = `${chars.toLocaleString()} / ${LIMITS.bioMax.toLocaleString()} chars · ${words} words · ~${readSec}s read`;

    const pct = Math.min(100, (chars / LIMITS.bioMax) * 100);
    el.charProgressFill.style.width = `${pct}%`;
    el.charProgressFill.classList.toggle("warn", chars > LIMITS.bioMax * 0.88 && chars <= LIMITS.bioMax);
    el.charProgressFill.classList.toggle("danger", chars > LIMITS.bioMax);

    const orig = state.originalTexts[state.activeBioIdx];
    el.restoreBtn.classList.toggle("hidden", orig === undefined || orig === text);
  }

  function updateScoreUI(score) {
    if (!score) return;
    el.scoreBadge.textContent = String(score.total);
    el.scoreBadge.classList.toggle("warn", score.total < 75);
    el.scoreGrade.textContent = `${score.grade} · Quality Score`;

    if (score.tips && score.tips.length) {
      el.scoreTipsList.innerHTML = score.tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("");
      el.scoreTips.classList.remove("hidden");
    } else {
      el.scoreTips.classList.add("hidden");
    }
  }

  function syncActiveBioUI() {
    const bio = state.bios[state.activeBioIdx];
    if (!bio) return;
    el.bioEditor.value = bio.text;
    updateMetricsUI(bio.text);
    updateScoreUI(bio.score);
    renderLinkedInPreview();
  }

  function renderLinkedInPreview() {
    const bio = state.bios[state.activeBioIdx];
    const headline = state.headlines[state.activeHeadlineIdx];
    if (!bio) return;

    const displayName = state.lastContext.name || "Your Name";
    const initials = displayName
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((s) => s[0].toUpperCase())
      .join("") || "IN";

    el.liAvatar.textContent = initials;
    el.liName.textContent = displayName;
    el.liHeadline.textContent = headline ? headline.text : state.lastContext.role || "Your LinkedIn Headline";
    el.liMeta.textContent = `${state.lastContext.industry || "Industry"} · 500+ connections`;

    const text = bio.text;
    if (text.length > FOLD_CHARS && !state.previewExpanded) {
      const cut = text.slice(0, FOLD_CHARS).trimEnd();
      el.liAboutText.innerHTML = `${escapeHtml(cut)}<span class="see-more-inline" id="inlineSeeMore"> …see more</span>`;
      $("inlineSeeMore")?.addEventListener("click", () => {
        state.previewExpanded = true;
        renderLinkedInPreview();
      });
      el.toggleFoldBtn.textContent = "Expand full bio";
    } else {
      el.liAboutText.textContent = text;
      el.toggleFoldBtn.textContent = "Simulate fold";
    }
  }

  function renderHeadlines() {
    el.headlinesList.innerHTML = state.headlines
      .map(
        (h, i) => `
      <div class="headline-item ${i === state.activeHeadlineIdx ? "selected" : ""}" data-idx="${i}">
        <div class="headline-body">
          <div class="headline-meta">
            <span class="headline-label">${escapeHtml(h.label)}</span>
            <span class="headline-count">${h.text.length} / ${LIMITS.headlineMax}</span>
          </div>
          <p class="headline-text">${escapeHtml(h.text)}</p>
        </div>
        <button type="button" class="btn btn-ghost btn-sm js-copy-headline">Copy</button>
      </div>`
      )
      .join("");

    el.headlinesList.querySelectorAll(".headline-item").forEach((item) => {
      const idx = Number(item.dataset.idx);
      item.addEventListener("click", (e) => {
        if (e.target.closest(".js-copy-headline")) return;
        state.activeHeadlineIdx = idx;
        renderHeadlines();
        renderLinkedInPreview();
      });
      item.querySelector(".js-copy-headline").addEventListener("click", () => {
        copyText(state.headlines[idx].text, "Headline copied!");
      });
    });
  }

  async function refreshScoreFromServer(text) {
    if (!text.trim()) return;
    try {
      const res = await fetch("/api/score", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          role: state.lastContext.role,
          industry: state.lastContext.industry,
          skills: state.lastContext.skills,
          keywords: state.lastContext.keywords,
        }),
      });
      if (!res.ok) return;
      const data = await res.json();
      if (state.bios[state.activeBioIdx]) {
        state.bios[state.activeBioIdx].score = data.score;
        updateScoreUI(data.score);
      }
    } catch {
      // Ignore transient scoring errors while typing
    }
  }

  async function copyText(text, successMsg) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(successMsg);
    } catch {
      const temp = document.createElement("textarea");
      temp.value = text;
      document.body.appendChild(temp);
      temp.select();
      document.execCommand("copy");
      document.body.removeChild(temp);
      showToast(successMsg);
    }
  }

  function exportCurrentBio() {
    const bio = state.bios[state.activeBioIdx];
    const headline = state.headlines[state.activeHeadlineIdx];
    if (!bio) return;

    const content = [
      `LinkedIn Bio (${bio.title})`,
      `Role: ${state.lastContext.role || "N/A"}`,
      `Industry: ${state.lastContext.industry || "N/A"}`,
      "",
      "--- HEADLINE ---",
      headline ? headline.text : "(None selected)",
      "",
      "--- ABOUT / BIO ---",
      bio.text,
      "",
    ].join("\n");

    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const slug = (state.lastContext.role || "linkedin-bio").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    a.download = `${slug || "linkedin"}-bio.txt`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast("Exported bio as .txt file!");
  }

  function setViewMode(mode) {
    const isPreview = mode === "preview";
    el.viewEditorBtn.classList.toggle("active", !isPreview);
    el.viewEditorBtn.setAttribute("aria-selected", String(!isPreview));
    el.viewPreviewBtn.classList.toggle("active", isPreview);
    el.viewPreviewBtn.setAttribute("aria-selected", String(isPreview));
    el.editorView.classList.toggle("hidden", isPreview);
    el.previewView.classList.toggle("hidden", !isPreview);
    if (isPreview) renderLinkedInPreview();
  }

  // Event bindings
  function bindEvents() {
    el.form.addEventListener("submit", handleGenerate);
    el.ctaSelect.addEventListener("change", toggleCustomCta);

    el.skillsWrap.addEventListener("click", () => el.skillEntry.focus());
    el.skillEntry.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === ",") {
        e.preventDefault();
        addSkill(el.skillEntry.value);
        el.skillEntry.value = "";
      } else if (e.key === "Backspace" && !el.skillEntry.value && state.skills.length) {
        state.skills.pop();
        renderSkills();
      }
    });
    el.skillEntry.addEventListener("blur", () => {
      if (el.skillEntry.value.trim()) {
        addSkill(el.skillEntry.value);
        el.skillEntry.value = "";
      }
    });

    el.resetFormBtn.addEventListener("click", () => {
      el.form.reset();
      state.skills = [];
      renderSkills();
      toggleCustomCta();
      clearErrors();
      showToast("Form cleared.");
    });

    el.tryExampleBtn.addEventListener("click", () => {
      if (state.presets.length) {
        applyPreset(state.presets[0].data, true);
      } else {
        applyPreset(
          {
            name: "Priya Nair",
            role: "Full-Stack Software Engineer",
            industry: "FinTech & SaaS",
            skills: ["TypeScript", "React", "Python", "AWS"],
            achievements: ["Cut API latency by 48% across services handling 2M+ users"],
          },
          true
        );
      }
    });

    el.bioEditor.addEventListener("input", () => {
      const bio = state.bios[state.activeBioIdx];
      if (!bio) return;
      bio.text = el.bioEditor.value;
      updateMetricsUI(bio.text);
      renderLinkedInPreview();
      clearTimeout(scoreTimer);
      scoreTimer = setTimeout(() => refreshScoreFromServer(bio.text), 450);
    });

    el.restoreBtn.addEventListener("click", () => {
      const orig = state.originalTexts[state.activeBioIdx];
      if (orig === undefined || !state.bios[state.activeBioIdx]) return;
      state.bios[state.activeBioIdx].text = orig;
      syncActiveBioUI();
      showToast("Restored original generated draft.");
    });

    el.copyBioBtn.addEventListener("click", () => {
      const bio = state.bios[state.activeBioIdx];
      if (bio) copyText(bio.text, "LinkedIn bio copied to clipboard!");
    });

    el.downloadBtn.addEventListener("click", exportCurrentBio);

    el.saveBioBtn.addEventListener("click", () => {
      const bio = state.bios[state.activeBioIdx];
      if (!bio) return;
      const headline = state.headlines[state.activeHeadlineIdx];
      state.saved.unshift({
        id: `save-${Date.now()}`,
        role: state.lastContext.role || bio.title,
        title: bio.title,
        text: bio.text,
        headline: headline ? headline.text : "",
        score: bio.score,
        dateLabel: new Date().toLocaleDateString(),
      });
      persistSaved();
      showToast("Saved bio to your browser!");
    });

    el.viewEditorBtn.addEventListener("click", () => setViewMode("editor"));
    el.viewPreviewBtn.addEventListener("click", () => setViewMode("preview"));

    el.toggleFoldBtn.addEventListener("click", () => {
      state.previewExpanded = !state.previewExpanded;
      renderLinkedInPreview();
    });

    el.savedDrawerBtn.addEventListener("click", () => {
      toggleSavedDrawer(el.savedPanel.classList.contains("hidden"));
    });
    el.closeSavedBtn.addEventListener("click", () => toggleSavedDrawer(false));

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !el.savedPanel.classList.contains("hidden")) {
        toggleSavedDrawer(false);
      }
    });
  }

  // Init
  initTheme();
  loadSaved();
  bindEvents();
  loadHealth();
  loadPresets();
})();
