(function () {
  var scriptEl =
    document.currentScript ||
    document.querySelector('script[src*="password_toggle.js"]');
  var showLabel = (scriptEl && scriptEl.dataset.show) || "Show password";
  var hideLabel = (scriptEl && scriptEl.dataset.hide) || "Hide password";

  var EYE_SVG =
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" ' +
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>' +
    '<circle cx="12" cy="12" r="3"/>' +
    "</svg>";

  var EYE_OFF_SVG =
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" ' +
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>' +
    '<path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>' +
    '<path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/>' +
    '<line x1="1" y1="1" x2="23" y2="23"/>' +
    "</svg>";

  function setButtonState(btn, isVisible) {
    var label = isVisible ? hideLabel : showLabel;
    btn.innerHTML = isVisible ? EYE_OFF_SVG : EYE_SVG;
    btn.setAttribute("aria-label", label);
    btn.setAttribute("title", label);
    btn.setAttribute("aria-pressed", isVisible ? "true" : "false");
  }

  function enhancePassword(input) {
    if (input.dataset.pwEnhanced === "1") return;
    input.dataset.pwEnhanced = "1";

    var wrap = input.parentNode;
    if (!wrap || !wrap.classList.contains("password-field")) {
      wrap = document.createElement("div");
      wrap.className = "password-field";
      input.parentNode.insertBefore(wrap, input);
      wrap.appendChild(input);
    }

    var btn = wrap.querySelector(".password-toggle");
    if (!btn) {
      btn = document.createElement("button");
      btn.type = "button";
      btn.className = "password-toggle";
      wrap.appendChild(btn);
    }

    setButtonState(btn, input.type === "text");

    btn.addEventListener("click", function () {
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      setButtonState(btn, show);
    });
  }

  function init() {
    document.querySelectorAll('input[type="password"]').forEach(enhancePassword);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();