(function () {
  var closeActive = null;

  var CHEVRON_SVG =
    '<svg class="cs-chevron" viewBox="0 0 20 20" width="18" height="18" fill="none" ' +
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M6 8l4 4 4-4"/></svg>';

  var CHECK_SVG =
    '<svg class="cs-check" viewBox="0 0 20 20" width="16" height="16" fill="none" ' +
    'stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M4.5 10.5l3.5 3.5 7.5-7.5"/></svg>';

  var SEARCH_SVG =
    '<svg class="cs-search-icon" viewBox="0 0 20 20" width="15" height="15" fill="none" ' +
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<circle cx="9" cy="9" r="6"/><path d="M13.5 13.5L17 17"/></svg>';

  function isArabic() {
    var html = document.documentElement;
    return html.lang === "ar" || html.dir === "rtl";
  }

  function isPlaceholderOption(opt) {
    if (!opt) return true;
    var text = (opt.text || "").trim();
    return opt.value === "" && (text === "" || /^[-–—]+$/.test(text));
  }

  function detectDoctorSelect(select) {
    var hint = ((select.name || "") + " " + (select.id || "")).toLowerCase();
    if (hint.indexOf("doctor") !== -1) return true;
    var drCount = 0;
    for (var i = 0; i < select.options.length; i++) {
      if (/^\s*(dr\.?|د\.?)\s+/i.test(select.options[i].text)) drCount++;
    }
    return drCount >= 2;
  }

  function getInitial(text) {
    var clean = (text || "")
      .trim()
      .replace(/^(dr\.?|prof\.?|د\.?)\s*/i, "")
      .trim();
    return clean ? clean.charAt(0).toUpperCase() : "?";
  }

  function getDisplayLabel(opt, isDoctor) {
    if (!opt) return "";
    var text = (opt.text || "").trim();
    if (opt.value === "" && (text === "" || /^[-–—]+$/.test(text))) {
      if (isArabic()) return isDoctor ? "اختر دكتورًا..." : "اختر...";
      return isDoctor ? "Select a doctor..." : "Select an option...";
    }
    return text;
  }

  function enhanceSelect(select) {
    if (
      select.dataset.csEnhanced ||
      select.dataset.csSkip === "1" ||
      select.classList.contains("dp-select") ||
      select.closest(".dp-popover") ||
      select.multiple ||
      select.size > 1
    ) {
      return;
    }
    select.dataset.csEnhanced = "1";

    var isDoctor = detectDoctorSelect(select);
    var listId = "cs-list-" + Math.random().toString(36).slice(2, 9);

    var wrap = document.createElement("div");
    wrap.className = "cs-wrap" + (isDoctor ? " cs-doctor" : "");
    select.parentNode.insertBefore(wrap, select);
    wrap.appendChild(select);

    select.classList.add("cs-native");
    select.tabIndex = -1;
    select.setAttribute("aria-hidden", "true");

    var trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "cs-trigger";
    trigger.setAttribute("role", "combobox");
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    trigger.setAttribute("aria-controls", listId);

    var triggerContent = document.createElement("span");
    triggerContent.className = "cs-trigger-content";
    trigger.appendChild(triggerContent);

    var chevronWrap = document.createElement("span");
    chevronWrap.className = "cs-chevron-wrap";
    chevronWrap.innerHTML = CHEVRON_SVG;
    trigger.appendChild(chevronWrap);
    wrap.appendChild(trigger);

    var pop = document.createElement("div");
    pop.className = "cs-popover" + (isDoctor ? " cs-doctor-pop" : "");
    pop.hidden = true;

    var searchWrap = document.createElement("div");
    searchWrap.className = "cs-search-wrap";
    searchWrap.innerHTML = SEARCH_SVG;

    var searchInput = document.createElement("input");
    searchInput.type = "text";
    searchInput.className = "cs-search";
    searchInput.setAttribute("autocomplete", "off");
    searchInput.placeholder = isArabic()
      ? (isDoctor ? "ابحث عن دكتور..." : "ابحث...")
      : (isDoctor ? "Search doctor..." : "Search...");
    searchWrap.appendChild(searchInput);
    pop.appendChild(searchWrap);

    var list = document.createElement("div");
    list.className = "cs-list";
    list.id = listId;
    list.setAttribute("role", "listbox");
    pop.appendChild(list);

    document.body.appendChild(pop);

    var isOpen = false;
    var highlightedIndex = -1;
    var visibleButtons = [];

    function syncTrigger() {
      var selectedOpt = select.options[select.selectedIndex] || select.options[0];
      var empty = isPlaceholderOption(selectedOpt);
      trigger.disabled = !!select.disabled;
      wrap.classList.toggle("cs-disabled", !!select.disabled);

      triggerContent.innerHTML = "";
      if (isDoctor && selectedOpt && !empty) {
        var av = document.createElement("span");
        av.className = "cs-avatar cs-avatar-sm";
        av.setAttribute("aria-hidden", "true");
        av.textContent = getInitial(selectedOpt.text);
        triggerContent.appendChild(av);
      }

      var labelSpan = document.createElement("span");
      labelSpan.className = "cs-trigger-text" + (empty ? " cs-placeholder" : "");
      labelSpan.textContent = getDisplayLabel(selectedOpt, isDoctor);
      triggerContent.appendChild(labelSpan);
    }

    function setHighlighted(index) {
      for (var i = 0; i < visibleButtons.length; i++) {
        visibleButtons[i].classList.remove("cs-active");
      }
      if (index < 0 || index >= visibleButtons.length) {
        highlightedIndex = -1;
        return;
      }
      highlightedIndex = index;
      var btn = visibleButtons[index];
      btn.classList.add("cs-active");
      btn.scrollIntoView({ block: "nearest" });
    }

    function chooseOption(optValue) {
      var prev = select.value;
      select.value = optValue;
      syncTrigger();
      close();
      trigger.focus();
      if (prev !== optValue) {
        select.dispatchEvent(new Event("input", { bubbles: true }));
        select.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }

    function renderOptionButton(opt) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cs-option";
      btn.setAttribute("role", "option");
      btn.dataset.value = opt.value;

      var empty = isPlaceholderOption(opt);
      var selected = opt.index === select.selectedIndex;
      btn.setAttribute("aria-selected", selected ? "true" : "false");

      if (empty) btn.classList.add("cs-option-placeholder");
      if (selected) btn.classList.add("cs-selected");
      if (opt.disabled) {
        btn.disabled = true;
        btn.classList.add("cs-option-disabled");
      }

      var main = document.createElement("span");
      main.className = "cs-option-main";

      if (isDoctor && !empty) {
        var av = document.createElement("span");
        av.className = "cs-avatar";
        av.setAttribute("aria-hidden", "true");
        av.textContent = getInitial(opt.text);
        main.appendChild(av);
      }

      var txt = document.createElement("span");
      txt.className = "cs-option-text";
      txt.textContent = getDisplayLabel(opt, isDoctor);
      main.appendChild(txt);
      btn.appendChild(main);

      if (selected) {
        var chk = document.createElement("span");
        chk.className = "cs-check-wrap";
        chk.innerHTML = CHECK_SVG;
        btn.appendChild(chk);
      }

      if (!opt.disabled) {
        btn.addEventListener("mouseenter", function () {
          var idx = visibleButtons.indexOf(btn);
          if (idx !== -1) setHighlighted(idx);
        });
        btn.addEventListener("click", function () {
          chooseOption(opt.value);
        });
      }

      return btn;
    }

    function renderList(query) {
      var q = (query || "").trim().toLowerCase();
      list.innerHTML = "";
      visibleButtons = [];
      highlightedIndex = -1;

      var totalOptions = select.options.length;
      searchWrap.hidden = totalOptions < 6;

      var matchedAny = false;
      var children = select.children;

      for (var i = 0; i < children.length; i++) {
        var child = children[i];
        if (child.tagName === "OPTGROUP") {
          var groupWrap = document.createElement("div");
          groupWrap.className = "cs-group";
          var groupLabel = document.createElement("div");
          groupLabel.className = "cs-group-label";
          groupLabel.textContent = child.label;
          groupWrap.appendChild(groupLabel);

          var groupHasMatch = false;
          for (var j = 0; j < child.children.length; j++) {
            var gOpt = child.children[j];
            if (gOpt.tagName !== "OPTION") continue;
            var gLabel = getDisplayLabel(gOpt, isDoctor).toLowerCase();
            var gRaw = (gOpt.text || "").toLowerCase();
            if (q && gLabel.indexOf(q) === -1 && gRaw.indexOf(q) === -1) continue;
            var gBtn = renderOptionButton(gOpt);
            groupWrap.appendChild(gBtn);
            if (!gOpt.disabled) visibleButtons.push(gBtn);
            groupHasMatch = true;
            matchedAny = true;
          }
          if (groupHasMatch) list.appendChild(groupWrap);
        } else if (child.tagName === "OPTION") {
          var label = getDisplayLabel(child, isDoctor).toLowerCase();
          var raw = (child.text || "").toLowerCase();
          if (q && label.indexOf(q) === -1 && raw.indexOf(q) === -1) continue;
          var btn = renderOptionButton(child);
          list.appendChild(btn);
          if (!child.disabled) visibleButtons.push(btn);
          matchedAny = true;
        }
      }

      if (!matchedAny) {
        var emptyEl = document.createElement("div");
        emptyEl.className = "cs-empty";
        emptyEl.textContent = isArabic() ? "لا توجد نتائج مطابقة" : "No matching options";
        list.appendChild(emptyEl);
      } else {
        var selIdx = -1;
        for (var k = 0; k < visibleButtons.length; k++) {
          if (visibleButtons[k].classList.contains("cs-selected")) {
            selIdx = k;
            break;
          }
        }
        if (q) {
          setHighlighted(0);
        } else if (selIdx !== -1) {
          setHighlighted(selIdx);
        }
      }
    }

    function positionPopover() {
      var rect = trigger.getBoundingClientRect();
      if (rect.bottom < 0 || rect.top > window.innerHeight) {
        close();
        return;
      }

      var vw = window.innerWidth;
      var vh = window.innerHeight;
      var rtl = document.documentElement.dir === "rtl";
      pop.dir = rtl ? "rtl" : "ltr";

      var width = Math.max(rect.width, 220);
      width = Math.min(width, vw - 16);
      pop.style.width = width + "px";

      var spaceBelow = vh - rect.bottom - 12;
      var spaceAbove = rect.top - 12;
      var openUp = spaceBelow < 190 && spaceAbove > spaceBelow;
      var available = openUp ? spaceAbove : spaceBelow;
      var maxTotal = Math.max(150, Math.min(320, available));
      var searchHeight = searchWrap.hidden ? 0 : 52;
      list.style.maxHeight = Math.max(96, maxTotal - searchHeight - 12) + "px";

      var left = rtl ? rect.right - width : rect.left;
      left = Math.max(8, Math.min(left, vw - width - 8));
      pop.style.left = left + "px";

      if (openUp) {
        pop.style.top = "auto";
        pop.style.bottom = (vh - rect.top + 6) + "px";
        pop.classList.add("cs-up");
      } else {
        pop.style.bottom = "auto";
        pop.style.top = (rect.bottom + 6) + "px";
        pop.classList.remove("cs-up");
      }
    }

    function open() {
      if (select.disabled || isOpen) return;
      if (closeActive && closeActive !== close) closeActive();
      document.dispatchEvent(new CustomEvent("ui:close-popovers", { detail: { except: close } }));

      isOpen = true;
      closeActive = close;
      searchInput.value = "";
      renderList("");
      pop.hidden = false;
      wrap.classList.add("cs-open");
      trigger.setAttribute("aria-expanded", "true");
      positionPopover();

      if (!searchWrap.hidden) {
        requestAnimationFrame(function () {
          searchInput.focus();
        });
      }
    }

    function close() {
      if (!isOpen) return;
      isOpen = false;
      if (closeActive === close) closeActive = null;
      pop.hidden = true;
      wrap.classList.remove("cs-open");
      trigger.setAttribute("aria-expanded", "false");
    }

    trigger.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();
      if (isOpen) close();
      else open();
    });

    trigger.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        open();
      } else if (e.key === "Escape") {
        close();
      }
    });

    pop.addEventListener("click", function (e) {
      e.stopPropagation();
    });

    searchInput.addEventListener("input", function () {
      renderList(searchInput.value);
      positionPopover();
    });

    function handleMenuKeydown(e) {
      if (!isOpen) return;
      if (e.key === "Escape") {
        e.preventDefault();
        close();
        trigger.focus();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        if (visibleButtons.length) {
          setHighlighted((highlightedIndex + 1) % visibleButtons.length);
        }
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (visibleButtons.length) {
          setHighlighted(
            highlightedIndex <= 0 ? visibleButtons.length - 1 : highlightedIndex - 1
          );
        }
      } else if (e.key === "Home") {
        e.preventDefault();
        if (visibleButtons.length) setHighlighted(0);
      } else if (e.key === "End") {
        e.preventDefault();
        if (visibleButtons.length) setHighlighted(visibleButtons.length - 1);
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (highlightedIndex >= 0 && visibleButtons[highlightedIndex]) {
          chooseOption(visibleButtons[highlightedIndex].dataset.value);
        }
      } else if (e.key === "Tab") {
        close();
      }
    }

    searchInput.addEventListener("keydown", handleMenuKeydown);
    list.addEventListener("keydown", handleMenuKeydown);
    pop.addEventListener("keydown", function (e) {
      if (e.target === pop) handleMenuKeydown(e);
    });

    if (select.id) {
      var safeId = window.CSS && CSS.escape ? CSS.escape(select.id) : select.id;
      var lbl = document.querySelector('label[for="' + safeId + '"]');
      if (lbl) {
        lbl.addEventListener("click", function (e) {
          e.preventDefault();
          if (!select.disabled) {
            trigger.focus();
            open();
          }
        });
      }
    }

    select.addEventListener("focus", function () {
      trigger.focus();
    });

    select.addEventListener("change", syncTrigger);

    if (select.form) {
      select.form.addEventListener("reset", function () {
        setTimeout(syncTrigger, 0);
      });
    }

    document.addEventListener("mousedown", function (e) {
      if (isOpen && !wrap.contains(e.target) && !pop.contains(e.target)) {
        close();
      }
    });

    document.addEventListener("ui:close-popovers", function (e) {
      if (isOpen && (!e.detail || e.detail.except !== close)) {
        close();
      }
    });

    window.addEventListener("resize", function () {
      if (isOpen) positionPopover();
    });

    window.addEventListener(
      "scroll",
      function (e) {
        if (isOpen && !(e.target && pop.contains(e.target))) {
          positionPopover();
        }
      },
      true
    );

    if (window.MutationObserver) {
      var observer = new MutationObserver(function () {
        syncTrigger();
        if (isOpen) renderList(searchInput.value);
      });
      observer.observe(select, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ["disabled"]
      });
    }

    syncTrigger();
  }

  function init() {
    document.querySelectorAll("select").forEach(enhanceSelect);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();