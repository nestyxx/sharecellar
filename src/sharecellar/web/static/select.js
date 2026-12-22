/* Listes déroulantes dessinées comme dans le Webgest (reprise de son listes-deroulantes.js) : le <select> reste
   l'élément du formulaire (valeur, libellé, évènements) ; seul le menu ouvert est redessiné. Sur écran tactile,
   le sélecteur natif est conservé. Aucun innerHTML. */
"use strict";
(function () {
  if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) return;

  let pop = null, list = null, rows = [], active = -1, typed = "", typedTimer = null;

  const eligible = (el) => el && el.tagName === "SELECT" && !el.multiple && !(el.size > 1);

  function close() {
    if (pop) pop.remove();
    pop = null; list = null; rows = []; active = -1;
  }
  function highlight(i, scroll) {
    if (rows[active]) rows[active].el.classList.remove("on");
    active = i;
    if (rows[i]) {
      rows[i].el.classList.add("on");
      if (scroll) rows[i].el.scrollIntoView({ block: "nearest" });
    }
  }
  function choose(i) {
    const row = rows[i], select = list;
    if (!row || !select) return;
    const changed = select.selectedIndex !== row.index;
    close();
    select.focus();
    if (changed) {
      select.selectedIndex = row.index;
      select.dispatchEvent(new Event("input", { bubbles: true }));
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }
  function addRow(option) {
    const el = document.createElement("div");
    el.className = "pop-row" + (option.selected ? " chosen" : "");
    el.setAttribute("role", "option");
    el.setAttribute("aria-selected", String(option.selected));
    const text = document.createElement("span");
    text.textContent = option.textContent;
    el.appendChild(text);
    if (option.selected) {
      const check = document.createElement("span");
      check.className = "ms sm";
      check.textContent = "check";
      el.appendChild(check);
    }
    const i = rows.length;
    el.addEventListener("mouseenter", () => highlight(i, false));
    el.addEventListener("mousedown", (e) => { e.preventDefault(); choose(i); });
    rows.push({ el, option, index: option.index });
    pop.appendChild(el);
  }
  function open(select) {
    if (select.disabled) return;
    close();
    list = select;
    pop = document.createElement("div");
    pop.className = "pop";
    pop.setAttribute("role", "listbox");
    Array.from(select.options).forEach(addRow);
    // Une fenêtre modale est au-dessus de tout : le menu doit être à l'intérieur pour rester visible.
    (select.closest("dialog") || document.body).appendChild(pop);
    const r = select.getBoundingClientRect(), max = 288;
    const below = window.innerHeight - r.bottom - 8, above = r.top - 8;
    pop.style.minWidth = r.width + "px";
    pop.style.left = Math.max(8, Math.min(r.left, window.innerWidth - pop.offsetWidth - 8)) + "px";
    if (pop.scrollHeight > below && above > below) {
      pop.style.maxHeight = Math.min(max, above) + "px";
      pop.style.bottom = window.innerHeight - r.top + 4 + "px";
    } else {
      pop.style.maxHeight = Math.min(max, below) + "px";
      pop.style.top = r.bottom + 4 + "px";
    }
    const current = rows.findIndex((x) => x.index === select.selectedIndex);
    highlight(current >= 0 ? current : 0, true);
  }
  const move = (step) => { if (rows.length) highlight(Math.max(0, Math.min(rows.length - 1, active + step)), true); };

  document.addEventListener("mousedown", (e) => {
    const select = e.target.closest ? e.target.closest("select") : null;
    if (eligible(select)) {
      e.preventDefault();
      select.focus();
      if (list === select) close(); else open(select);
      return;
    }
    if (pop && !(e.target.closest && e.target.closest(".pop"))) close();
  }, true);

  document.addEventListener("keydown", (e) => {
    if (pop) {
      if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
      else if (e.key === "Home") { e.preventDefault(); highlight(0, true); }
      else if (e.key === "End") { e.preventDefault(); highlight(rows.length - 1, true); }
      else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(active); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); const s = list; close(); if (s) s.focus(); }
      else if (e.key === "Tab") close();
      else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
        clearTimeout(typedTimer);
        typed += e.key.toLowerCase();
        typedTimer = setTimeout(() => { typed = ""; }, 700);
        const i = rows.findIndex((x) => x.option.textContent.trim().toLowerCase().startsWith(typed));
        if (i >= 0) highlight(i, true);
      }
      return;
    }
    if (eligible(e.target) && (e.key === " " || e.key === "Enter" || e.key === "F4" || (e.altKey && e.key === "ArrowDown"))) {
      e.preventDefault();
      open(e.target);
    }
  }, true);

  window.addEventListener("resize", close);
  window.addEventListener("hashchange", close);
  document.addEventListener("scroll", (e) => {
    if (pop && !(e.target && e.target.nodeType === 1 && e.target.closest(".pop"))) close();
  }, true);
})();
