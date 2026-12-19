(() => {
  const triggerSwitch = (form) => {
    if (!form || form.dataset.busy === "1") return;
    form.dataset.busy = "1";
    const next = form.dataset.lang === "ar" ? "en" : "ar";
    form.dataset.lang = next;
    form.classList.add("is-switching");
    form.querySelectorAll(".lang-btn").forEach((btn) => {
      const on = btn.value === next;
      btn.classList.toggle("active", on);
      if (on) btn.setAttribute("aria-current", "true");
      else btn.removeAttribute("aria-current");
    });
    let hidden = form.querySelector('input[type="hidden"][name="lang"]');
    if (!hidden) {
      hidden = document.createElement("input");
      hidden.type = "hidden";
      hidden.name = "lang";
      form.appendChild(hidden);
    }
    hidden.value = next;
    setTimeout(() => form.submit(), 180);
  };

  document.querySelectorAll("form.lang-switch").forEach((form) => {
    form.addEventListener("click", (e) => {
      e.preventDefault();
      triggerSwitch(form);
    });
  });

  document.addEventListener("keydown", (e) => {
    if (!e.altKey || e.ctrlKey || e.metaKey || e.key.toLowerCase() !== "l") return;
    const tag = (document.activeElement?.tagName || "").toLowerCase();
    if (["input", "textarea", "select"].includes(tag) || document.activeElement?.isContentEditable) return;
    const form = document.querySelector("form.lang-switch");
    if (form) { e.preventDefault(); triggerSwitch(form); }
  });
})();
