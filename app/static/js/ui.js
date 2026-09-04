// UniPulse UI — small, vanilla, progressive. Nothing here is required for the
// page to work: tabs fall back to all-sections-visible, the drawer to the
// full nav, copy to selecting the text by hand.
(function () {
  "use strict";

  // ── Mobile nav drawer ────────────────────────────────────────────────────
  var toggle = document.querySelector("[data-nav-toggle]");
  var drawer = document.querySelector("[data-drawer]");
  if (toggle && drawer) {
    toggle.addEventListener("click", function () {
      var open = drawer.hasAttribute("data-open");
      if (open) { drawer.removeAttribute("data-open"); }
      else { drawer.setAttribute("data-open", ""); }
    });
    drawer.addEventListener("click", function (e) {
      if (e.target === drawer) { drawer.removeAttribute("data-open"); }
    });
  }

  // ── Client-side tabs on detail pages ─────────────────────────────────────
  // Markup:  <div class="tabs" data-tabs> <button class="tab" data-tab="x">…
  //          <div class="tabpanel" data-panel="x">…
  document.querySelectorAll("[data-tabs]").forEach(function (bar) {
    var group = bar.getAttribute("data-tabs");
    var scope = bar.closest("[data-tabscope]") || document;
    var tabs = Array.prototype.slice.call(bar.querySelectorAll(".tab"));
    var panels = Array.prototype.slice.call(
      scope.querySelectorAll('[data-panel][data-group="' + group + '"], [data-panel]')
    ).filter(function (p) {
      return !p.hasAttribute("data-group") || p.getAttribute("data-group") === group;
    });

    function select(name) {
      tabs.forEach(function (t) {
        t.setAttribute("aria-selected", t.getAttribute("data-tab") === name ? "true" : "false");
      });
      panels.forEach(function (p) {
        p.hidden = p.getAttribute("data-panel") !== name;
      });
      try { history.replaceState(null, "", "#" + name); } catch (e) {}
    }

    tabs.forEach(function (t) {
      t.setAttribute("role", "tab");
      t.addEventListener("click", function () { select(t.getAttribute("data-tab")); });
    });

    var initial = (location.hash || "").replace("#", "");
    var has = tabs.some(function (t) { return t.getAttribute("data-tab") === initial; });
    select(has ? initial : (tabs[0] && tabs[0].getAttribute("data-tab")));
  });

  // ── Client-side list filter (chips that narrow an already-loaded list) ───
  // Markup:  <div data-filter="reports"> chips: <button data-val="open">
  //          items:  <div data-filter-item="reports" data-tags="open resolved">
  document.querySelectorAll("[data-filter]").forEach(function (bar) {
    var name = bar.getAttribute("data-filter");
    var chips = Array.prototype.slice.call(bar.querySelectorAll("[data-val]"));
    var items = Array.prototype.slice.call(
      document.querySelectorAll('[data-filter-item="' + name + '"]')
    );
    function apply(val) {
      chips.forEach(function (c) {
        c.setAttribute("aria-current", c.getAttribute("data-val") === val ? "true" : "false");
      });
      var shown = 0;
      items.forEach(function (it) {
        var tags = (" " + (it.getAttribute("data-tags") || "") + " ");
        var ok = val === "all" || tags.indexOf(" " + val + " ") !== -1;
        it.hidden = !ok;
        if (ok) shown++;
      });
      var empty = document.querySelector('[data-filter-empty="' + name + '"]');
      if (empty) empty.hidden = shown !== 0;
    }
    chips.forEach(function (c) {
      c.addEventListener("click", function () { apply(c.getAttribute("data-val")); });
    });
    apply("all");
  });

  // ── Live text search over an already-loaded list ────────────────────────
  document.querySelectorAll("[data-search]").forEach(function (input) {
    var name = input.getAttribute("data-search");
    var items = Array.prototype.slice.call(
      document.querySelectorAll('[data-search-item="' + name + '"]')
    );
    var empty = document.querySelector('[data-search-empty="' + name + '"]');
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase();
      var shown = 0;
      items.forEach(function (it) {
        var hay = (it.getAttribute("data-text") || it.textContent).toLowerCase();
        var ok = !q || hay.indexOf(q) !== -1;
        it.hidden = !ok;
        if (ok) shown++;
      });
      if (empty) empty.hidden = shown !== 0 || !q;
    });
  });

  // ── Copy to clipboard ───────────────────────────────────────────────────
  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var text = btn.getAttribute("data-copy");
      if (navigator.clipboard) {
        navigator.clipboard.writeText(text).then(function () {
          var was = btn.getAttribute("aria-label") || "Copy";
          btn.setAttribute("aria-label", "Copied");
          setTimeout(function () { btn.setAttribute("aria-label", was); }, 1400);
        });
      }
    });
  });

  // ── Password show / hide ────────────────────────────────────────────────
  document.querySelectorAll("[data-eye]").forEach(function (btn) {
    var input = document.getElementById(btn.getAttribute("data-eye"));
    if (!input) return;
    btn.addEventListener("click", function () {
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      var on = btn.querySelector("svg");
      // swap the eye / eye-off glyph
      btn.innerHTML = show
        ? "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M17.9 17.9A10.6 10.6 0 0 1 12 19c-6.5 0-10-7-10-7a19.8 19.8 0 0 1 5.1-6M9.9 4.2A10.9 10.9 0 0 1 12 4c6.5 0 10 7 10 7a19.9 19.9 0 0 1-3.1 4.2M1 1l22 22M9.9 9.9a3 3 0 0 0 4.2 4.2'/></svg>"
        : "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z'/><circle cx='12' cy='12' r='3'/></svg>";
    });
  });

  // ── Live character counter ──────────────────────────────────────────────
  document.querySelectorAll("textarea[maxlength]").forEach(function (ta) {
    var out = ta.parentNode.querySelector("[data-count]");
    if (!out) return;
    function tick() { out.textContent = ta.value.length + " / " + ta.getAttribute("maxlength"); }
    ta.addEventListener("input", tick);
    tick();
  });
})();
