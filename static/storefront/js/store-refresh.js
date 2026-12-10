/* ==========================================================================
   Storefront refresh interactions
   Small, safe enhancements layered on top of store.js.
   ========================================================================== */

(function () {
  "use strict";

  var doc = document;
  var reduceMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ------------------------------------------------------------------
     Back to top
     ------------------------------------------------------------------ */

  function initBackToTop() {
    var button = doc.querySelector("[data-back-to-top]");
    if (!button) return;

    function sync() {
      button.classList.toggle("is-visible", window.scrollY > 620);
    }

    button.addEventListener("click", function () {
      window.scrollTo({
        top: 0,
        behavior: reduceMotion ? "auto" : "smooth",
      });
    });

    window.addEventListener("scroll", sync, { passive: true });
    sync();
  }

  /* ------------------------------------------------------------------
     Count-up numbers
     ------------------------------------------------------------------ */

  function animateCount(element) {
    var target = parseInt(element.getAttribute("data-count-up"), 10);
    if (!isFinite(target) || target <= 0) return;

    if (reduceMotion || !("requestAnimationFrame" in window)) {
      element.textContent = String(target);
      return;
    }

    var duration = 1300;
    var start = null;

    function frame(now) {
      if (start === null) start = now;
      var progress = Math.min((now - start) / duration, 1);
      var eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = String(Math.round(target * eased));
      if (progress < 1) window.requestAnimationFrame(frame);
      else element.textContent = String(target);
    }

    element.textContent = "0";
    window.requestAnimationFrame(frame);
  }

  function initCountUp() {
    var items = doc.querySelectorAll("[data-count-up]");
    if (!items.length) return;

    if (!("IntersectionObserver" in window)) {
      Array.prototype.forEach.call(items, animateCount);
      return;
    }

    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          animateCount(entry.target);
          observer.unobserve(entry.target);
        });
      },
      { threshold: 0.4 }
    );

    Array.prototype.forEach.call(items, function (item) {
      observer.observe(item);
    });
  }

  /* ------------------------------------------------------------------
     Image fade-in
     ------------------------------------------------------------------ */

  function markLoaded(image) {
    image.classList.add("is-loaded");
  }

  function initImageFade() {
    Array.prototype.forEach.call(
      doc.querySelectorAll(".sf-img-fade"),
      function (image) {
        if (image.complete) {
          markLoaded(image);
          if (image.naturalWidth === 0) image.classList.add("is-failed");
          return;
        }
        image.addEventListener("load", function () {
          markLoaded(image);
        });
        image.addEventListener("error", function () {
          markLoaded(image);
          image.classList.add("is-failed");
        });
      }
    );
  }

  /* ------------------------------------------------------------------
     Mobile menu close button
     ------------------------------------------------------------------ */

  function initMenuClose() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-menu-close]"),
      function (button) {
        button.addEventListener("click", function () {
          doc.body.classList.remove("nav-open");
          var toggle = doc.querySelector("[data-menu-toggle]");
          if (toggle) toggle.setAttribute("aria-expanded", "false");
        });
      }
    );
  }

  /* ------------------------------------------------------------------
     Category filter scroller
     ------------------------------------------------------------------ */

  function initFilterScroller() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-filter-scroller]"),
      function (scroller) {
        function syncEdges() {
          var max = scroller.scrollWidth - scroller.clientWidth;
          scroller.classList.toggle("has-start", scroller.scrollLeft > 4);
          scroller.classList.toggle(
            "has-end",
            max > 4 && scroller.scrollLeft < max - 4
          );
        }

        var active = scroller.querySelector(".filter-chip.active");
        if (active) {
          var offset =
            active.offsetLeft - scroller.clientWidth / 2 + active.offsetWidth / 2;
          if (offset > 0) scroller.scrollLeft = offset;
        }

        scroller.addEventListener("scroll", syncEdges, { passive: true });
        window.addEventListener("resize", syncEdges);
        syncEdges();
      }
    );
  }

  /* ------------------------------------------------------------------
     Shop toolbar shadow when stuck
     ------------------------------------------------------------------ */

  function initShopToolbar() {
    var toolbar = doc.querySelector(".sf-shop-toolbar");
    if (!toolbar) return;

    function sync() {
      var header = doc.getElementById("siteHeader");
      var offset = (header ? header.offsetHeight : 0) + 8;
      toolbar.classList.toggle(
        "is-stuck",
        toolbar.getBoundingClientRect().top <= offset
      );
    }

    window.addEventListener("scroll", sync, { passive: true });
    sync();
  }

  /* ------------------------------------------------------------------
     Boot
     ------------------------------------------------------------------ */

  initBackToTop();
  initCountUp();
  initImageFade();
  initMenuClose();
  initFilterScroller();
  initShopToolbar();
})();
