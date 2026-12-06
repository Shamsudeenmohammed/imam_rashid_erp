(function () {
  "use strict";

  var MINI_KEY = "erp.sidebar.mini";
  var DESKTOP = window.matchMedia("(min-width: 992px)");

  function isDesktop() {
    return DESKTOP.matches;
  }

  function readMini() {
    try {
      return localStorage.getItem(MINI_KEY) === "1";
    } catch (e) {
      return false;
    }
  }

  function setMini(mini) {
    document.body.classList.toggle("sidebar-mini", mini);
    try {
      localStorage.setItem(MINI_KEY, mini ? "1" : "0");
    } catch (e) { /* storage unavailable */ }
  }

  function initSidebar() {
    if (isDesktop()) {
      setMini(readMini());
    }

    var sidebar = document.getElementById("erpSidebar");
    var toggle = document.getElementById("sidebarToggle");
    var backdrop = document.getElementById("sidebarBackdrop");
    if (!sidebar || !toggle) return;

    function syncToggle() {
      var open = isDesktop()
        ? !document.body.classList.contains("sidebar-mini")
        : sidebar.classList.contains("show");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    }

    function openSidebar() {
      sidebar.classList.add("show");
      document.body.classList.add("erp-nav-open");
      syncToggle();
      var first = sidebar.querySelector(".erp-sidebar-nav .nav-link");
      if (first) first.focus({ preventScroll: true });
    }

    function closeSidebar(returnFocus) {
      sidebar.classList.remove("show");
      document.body.classList.remove("erp-nav-open");
      syncToggle();
      if (returnFocus) toggle.focus({ preventScroll: true });
    }

    toggle.addEventListener("click", function () {
      if (isDesktop()) {
        setMini(!document.body.classList.contains("sidebar-mini"));
        syncToggle();
      } else if (sidebar.classList.contains("show")) {
        closeSidebar(true);
      } else {
        openSidebar();
      }
    });

    if (backdrop) {
      backdrop.addEventListener("click", function () {
        closeSidebar(true);
      });
    }

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !isDesktop() && sidebar.classList.contains("show")) {
        closeSidebar(true);
      }
    });

    sidebar.addEventListener("click", function (event) {
      if (isDesktop()) return;
      if (event.target.closest("a")) {
        closeSidebar(false);
      }
    });

    function onDesktopChange() {
      if (isDesktop()) {
        closeSidebar(false);
        setMini(readMini());
      }
      syncToggle();
    }

    if (DESKTOP.addEventListener) {
      DESKTOP.addEventListener("change", onDesktopChange);
    } else if (DESKTOP.addListener) {
      DESKTOP.addListener(onDesktopChange);
    }

    syncToggle();
  }

  function initNavGroups() {
    document.querySelectorAll(".nav-group-btn").forEach(function (btn) {
      if (btn.getAttribute("data-active") === "1") {
        btn.closest(".nav-group").classList.add("open");
        btn.setAttribute("aria-expanded", "true");
      }
      btn.addEventListener("click", function () {
        var group = btn.closest(".nav-group");
        group.classList.toggle("open");
        btn.setAttribute("aria-expanded", group.classList.contains("open"));
      });
    });
  }

  /*
   * Turn data tables into labelled cards on phones. Labels are derived from
   * the table headers so every page gets the same responsive behaviour without
   * duplicating markup. Editable formset tables are left scrollable.
   */
  function initResponsiveTables() {
    document.querySelectorAll("table.erp-table").forEach(function (table) {
      if (table.classList.contains("formset-table")) return;

      var headers = [];
      table.querySelectorAll("thead th").forEach(function (th) {
        headers.push(th.textContent.replace(/\s+/g, " ").trim());
      });
      if (!headers.length) return;

      table.querySelectorAll("tbody tr").forEach(function (row) {
        var cells = row.children;
        if (cells.length === 1 && cells[0].hasAttribute("colspan")) return;

        Array.prototype.forEach.call(cells, function (cell, index) {
          if (cell.tagName !== "TD") return;
          var label = headers[index];
          if (!label) return;

          cell.setAttribute("data-label", label);
          if (!cell.querySelector(".erp-cell-value")) {
            var value = document.createElement("div");
            value.className = "erp-cell-value";
            while (cell.firstChild) {
              value.appendChild(cell.firstChild);
            }
            cell.appendChild(value);
          }
        });
      });

      table.classList.add("erp-table-stacked");
    });
  }

  function initAlerts() {
    var alerts = document.querySelectorAll(".erp-alert");
    setTimeout(function () {
      alerts.forEach(function (a) {
        var close = new bootstrap.Alert(a);
        close.close();
      });
    }, 6000);
  }

  document.addEventListener("DOMContentLoaded", function () {
    initSidebar();
    initNavGroups();
    initResponsiveTables();
    initAlerts();
  });
})();
