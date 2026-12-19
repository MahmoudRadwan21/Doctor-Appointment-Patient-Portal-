(function () {
  var MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];
  var DAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];
  var activeClose = null;

  function pad(n) {
    return n < 10 ? "0" + n : "" + n;
  }

  function toISO(y, m, d) {
    return y + "-" + pad(m + 1) + "-" + pad(d);
  }

  function parseISO(val) {
    if (!val || !/^\d{4}-\d{2}-\d{2}$/.test(val)) return null;
    var p = val.split("-").map(Number);
    var dt = new Date(p[0], p[1] - 1, p[2]);
    if (dt.getFullYear() !== p[0] || dt.getMonth() !== p[1] - 1 || dt.getDate() !== p[2]) {
      return null;
    }
    return dt;
  }

  function enhanceInput(input) {
    if (input.dataset.dpEnhanced) return;
    input.dataset.dpEnhanced = "1";

    input.type = "text";
    input.setAttribute("autocomplete", "off");
    input.setAttribute("inputmode", "numeric");
    input.placeholder = input.placeholder || "YYYY-MM-DD";

    var wrap = document.createElement("div");
    wrap.className = "dp-wrap";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);

    var trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "dp-trigger";
    trigger.setAttribute("aria-label", "Open calendar");
    trigger.innerHTML =
      '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">' +
      '<path fill="currentColor" d="M7 2a1 1 0 0 1 1 1v1h8V3a1 1 0 1 1 2 0v1h1a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3h1V3a1 1 0 0 1 1-1zm12 8H5v9a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-9zM6 6a1 1 0 0 0-1 1v1h14V7a1 1 0 0 0-1-1H6z"/>' +
      "</svg>";
    wrap.appendChild(trigger);

    var pop = document.createElement("div");
    pop.className = "dp-popover";
    pop.hidden = true;
    wrap.appendChild(pop);

    pop.addEventListener("click", function (e) {
      e.stopPropagation();
    });

    var today = new Date();
    var todayISO = toISO(today.getFullYear(), today.getMonth(), today.getDate());
    var viewYear = today.getFullYear();
    var viewMonth = today.getMonth();

    function render() {
      var selectedISO = parseISO(input.value) ? input.value : "";
      var firstDay = new Date(viewYear, viewMonth, 1).getDay();
      var daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();
      var prevDays = new Date(viewYear, viewMonth, 0).getDate();

      var monthOpts = "";
      for (var m = 0; m < 12; m++) {
        monthOpts += '<option value="' + m + '"' + (m === viewMonth ? " selected" : "") + ">" + MONTHS[m] + "</option>";
      }

      var yearOpts = "";
      for (var y = viewYear - 10; y <= viewYear + 10; y++) {
        yearOpts += '<option value="' + y + '"' + (y === viewYear ? " selected" : "") + ">" + y + "</option>";
      }

      var html =
        '<div class="dp-header">' +
          '<button type="button" class="dp-nav" data-dir="-1" aria-label="Previous month">&#8249;</button>' +
          '<div class="dp-selects">' +
            '<select class="dp-select dp-month-select" aria-label="Month">' + monthOpts + "</select>" +
            '<select class="dp-select dp-year-select" aria-label="Year">' + yearOpts + "</select>" +
          "</div>" +
          '<button type="button" class="dp-nav" data-dir="1" aria-label="Next month">&#8250;</button>' +
        "</div>" +
        '<div class="dp-body">' +
          '<div class="dp-weekdays">' +
            DAYS.map(function (d) { return "<span>" + d + "</span>"; }).join("") +
          "</div>" +
          '<div class="dp-grid">';

      for (var p = firstDay - 1; p >= 0; p--) {
        html += '<button type="button" class="dp-day dp-outside" tabindex="-1">' + (prevDays - p) + "</button>";
      }

      for (var d = 1; d <= daysInMonth; d++) {
        var iso = toISO(viewYear, viewMonth, d);
        var cls = "dp-day";
        if (iso === todayISO) cls += " dp-today";
        if (iso === selectedISO) cls += " dp-selected";
        html += '<button type="button" class="' + cls + '" data-date="' + iso + '">' + d + "</button>";
      }

      var total = firstDay + daysInMonth;
      var trailing = (7 - (total % 7)) % 7;
      for (var t = 1; t <= trailing; t++) {
        html += '<button type="button" class="dp-day dp-outside" tabindex="-1">' + t + "</button>";
      }

      html +=
          "</div>" +
        "</div>" +
        '<div class="dp-footer">' +
          '<button type="button" class="dp-btn-clear" data-action="clear">Clear</button>' +
          '<span class="dp-today-label">Today: ' + todayISO + "</span>" +
          '<button type="button" class="dp-btn-today" data-action="today">Today</button>' +
        "</div>";

      pop.innerHTML = html;

      pop.querySelectorAll(".dp-nav").forEach(function (btn) {
        btn.addEventListener("click", function () {
          viewMonth += Number(btn.dataset.dir);
          if (viewMonth < 0) { viewMonth = 11; viewYear -= 1; }
          if (viewMonth > 11) { viewMonth = 0; viewYear += 1; }
          render();
        });
      });

      pop.querySelector(".dp-month-select").addEventListener("change", function (e) {
        viewMonth = Number(e.target.value);
        render();
      });

      pop.querySelector(".dp-year-select").addEventListener("change", function (e) {
        viewYear = Number(e.target.value);
        render();
      });

      pop.querySelectorAll(".dp-day[data-date]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          input.value = btn.dataset.date;
          input.dispatchEvent(new Event("change", { bubbles: true }));
          close();
        });
      });

      pop.querySelector('[data-action="clear"]').addEventListener("click", function () {
        input.value = "";
        input.dispatchEvent(new Event("change", { bubbles: true }));
        close();
      });

      pop.querySelector('[data-action="today"]').addEventListener("click", function () {
        viewYear = today.getFullYear();
        viewMonth = today.getMonth();
        input.value = todayISO;
        input.dispatchEvent(new Event("change", { bubbles: true }));
        close();
      });
    }

    function open() {
      if (activeClose && activeClose !== close) { activeClose(); }
      document.dispatchEvent(new CustomEvent("ui:close-popovers", { detail: { except: close } }));
      var parsed = parseISO(input.value);
      if (parsed) {
        viewYear = parsed.getFullYear();
        viewMonth = parsed.getMonth();
      } else {
        viewYear = today.getFullYear();
        viewMonth = today.getMonth();
      }
      render();
      pop.hidden = false;
      wrap.classList.add("dp-open");
      activeClose = close;
    }

    function close() {
      pop.hidden = true;
      wrap.classList.remove("dp-open");
      if (activeClose === close) { activeClose = null; }
    }

    trigger.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();
      if (pop.hidden) open(); else close();
    });

    input.addEventListener("focus", open);
    input.addEventListener("click", function (e) {
      e.stopPropagation();
      if (pop.hidden) open();
    });

    document.addEventListener("mousedown", function (e) {
      if (!wrap.contains(e.target)) close();
    });

    document.addEventListener("ui:close-popovers", function (e) {
      if (!pop.hidden && (!e.detail || e.detail.except !== close)) {
        close();
      }
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
  }

  function init() {
    document.querySelectorAll('input[type="date"]').forEach(enhanceInput);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();