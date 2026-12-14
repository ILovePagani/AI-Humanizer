/* Page chrome only: example toggle, install tabs, copy buttons.
   The humanizer tool itself lives in app.js. Loaded as an external
   script so the strict CSP (script-src 'self') stays intact. */
(function () {
  "use strict";
  var beforeBtn = document.getElementById("btn-before");
  var afterBtn = document.getElementById("btn-after");
  if (beforeBtn && afterBtn) {
    var panelBefore = document.getElementById("panel-before");
    var panelAfter = document.getElementById("panel-after");
    var notesBefore = document.getElementById("notes-before");
    var notesAfter = document.getElementById("notes-after");
    var show = function (after) {
      beforeBtn.setAttribute("aria-pressed", after ? "false" : "true");
      afterBtn.setAttribute("aria-pressed", after ? "true" : "false");
      panelBefore.hidden = after;
      panelAfter.hidden = !after;
      notesBefore.hidden = after;
      notesAfter.hidden = !after;
    };
    beforeBtn.addEventListener("click", function () { show(false); });
    afterBtn.addEventListener("click", function () { show(true); });
  }

  var tabCode = document.getElementById("tab-code");
  var tabWeb = document.getElementById("tab-web");
  if (tabCode && tabWeb) {
    var paneCode = document.getElementById("pane-code");
    var paneWeb = document.getElementById("pane-web");
    var showTab = function (web) {
      tabCode.setAttribute("aria-selected", web ? "false" : "true");
      tabWeb.setAttribute("aria-selected", web ? "true" : "false");
      paneCode.hidden = web;
      paneWeb.hidden = !web;
    };
    tabCode.addEventListener("click", function () { showTab(false); });
    tabWeb.addEventListener("click", function () { showTab(true); });
  }

  var copyBtns = document.querySelectorAll("[data-copy]");
  copyBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var el = document.getElementById(btn.getAttribute("data-copy"));
      var text = el.innerText;
      function done() { btn.textContent = "Copied"; setTimeout(function () { btn.textContent = "Copy commands"; }, 1800); }
      function fallback() {
        var range = document.createRange();
        range.selectNodeContents(el);
        var sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        try { document.execCommand("copy"); } catch (e) {}
        done();
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, fallback);
      } else { fallback(); }
    });
  });
})();
