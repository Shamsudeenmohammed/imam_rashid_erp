/* ==========================================================================
   YADA TECH × SMT   storefront interactions
   Progressive enhancement only: every page still works without JavaScript.
   ========================================================================== */

(function () {
  "use strict";

  var doc = document;
  var body = doc.body;
  if (!body) return;

  var currency = body.getAttribute("data-currency") || "GHS";
  var csrfToken =
    (doc.querySelector('meta[name="csrf-token"]') || {}).content || "";
  var reduceMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var ICONS = {
    success: "bi-check-circle-fill",
    error: "bi-exclamation-triangle-fill",
    warning: "bi-exclamation-triangle-fill",
    info: "bi-info-circle-fill",
  };

  /* ------------------------------------------------------------------
     Helpers
     ------------------------------------------------------------------ */

  function formatMoney(value) {
    var amount = Number(value || 0);
    if (!isFinite(amount)) return "";
    try {
      return new Intl.NumberFormat(undefined, {
        style: "currency",
        currency: currency,
        currencyDisplay: "code",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }).format(amount);
    } catch (error) {
      return currency + " " + amount.toFixed(2);
    }
  }

  function setText(selector, text) {
    var element = doc.querySelector(selector);
    if (element) element.textContent = text;
  }

  function showToast(message, type) {
    var stack = doc.getElementById("toastStack");
    if (!stack || !message) return;
    while (stack.children.length >= 3) {
      stack.removeChild(stack.firstElementChild);
    }

    var toast = doc.createElement("div");
    toast.className = "toast toast-" + (type || "info");

    var icon = doc.createElement("i");
    icon.className = "bi " + (ICONS[type] || ICONS.info);
    icon.setAttribute("aria-hidden", "true");

    var copy = doc.createElement("span");
    copy.textContent = message;

    toast.appendChild(icon);
    toast.appendChild(copy);
    stack.appendChild(toast);

    window.setTimeout(function () {
      toast.classList.add("is-leaving");
      window.setTimeout(function () {
        if (toast.parentNode) toast.parentNode.removeChild(toast);
      }, 320);
    }, 4200);
  }

  function postForm(form, submitter) {
    var body = new FormData(form);
    // FormData does not include the clicked submit button, so append it
    // manually. The cart stepper relies on the button's name/value pair.
    if (submitter && submitter.name) {
      body.append(submitter.name, submitter.value);
    }

    var options = {
      method: "POST",
      body: body,
      credentials: "same-origin",
      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": csrfToken,
      },
    };

    return fetch(
      form.getAttribute("action") || window.location.href,
      options
    )
      .then(function (response) {
        return response
          .json()
          .catch(function () {
            return {};
          })
          .then(function (data) {
            if (!response.ok || !data.ok) {
              throw new Error(
                data.message || "Something went wrong. Please try again."
              );
            }
            return data;
          });
      });
  }

  function setBusy(element, busy) {
    if (!element) return;
    element.classList.toggle("is-loading", busy);
    if (element.tagName === "BUTTON") element.disabled = busy;
  }

  /* ------------------------------------------------------------------
     Cart badge and summary
     ------------------------------------------------------------------ */

  function updateCartCount(count) {
    var value = Number(count || 0);
    var badges = doc.querySelectorAll("[data-cart-count]");
    Array.prototype.forEach.call(badges, function (badge) {
      badge.textContent = value;
      badge.classList.toggle("is-empty", value === 0);
      badge.classList.remove("bump");
      void badge.offsetWidth;
      badge.classList.add("bump");
    });

    Array.prototype.forEach.call(
      doc.querySelectorAll(".cart-button"),
      function (button) {
        button.setAttribute(
          "aria-label",
          "Open cart, " + value + " item" + (value === 1 ? "" : "s")
        );
      }
    );
  }

  function updateCartSummary(subtotal) {
    var summary = doc.querySelector("[data-cart-summary]");
    if (!summary) return;

    subtotal = Number(subtotal || 0);
    var fee = Number(summary.getAttribute("data-delivery-fee") || 0);
    var threshold = Number(summary.getAttribute("data-free-threshold") || 0);
    var delivery = fee;
    if (threshold && subtotal >= threshold) delivery = 0;

    setText("[data-cart-subtotal]", formatMoney(subtotal));
    setText("[data-cart-total]", formatMoney(subtotal + delivery));

    var deliveryLabel = doc.querySelector("[data-cart-delivery]");
    if (deliveryLabel) {
      deliveryLabel.textContent =
        delivery === 0 ? "Free" : "From " + formatMoney(delivery);
    }

    var meter = doc.querySelector(".free-delivery-meter");
    if (meter && threshold) {
      var progress = meter.querySelector(".progress span");
      var label = meter.querySelector("p");
      var remaining = Math.max(0, threshold - subtotal);
      var percent = Math.min(100, (subtotal / threshold) * 100);
      if (progress) progress.style.width = percent + "%";
      if (label) {
        label.innerHTML =
          remaining > 0
            ? "You're <strong>" +
              formatMoney(remaining) +
              "</strong> away from free delivery."
            : "<strong>Free delivery unlocked.</strong>";
      }
      var bar = meter.querySelector(".progress");
      if (bar) bar.setAttribute("aria-valuenow", String(Math.round(percent)));
    }
  }

  function removeCartLine(line) {
    if (!line) return;
    line.classList.add("is-removing");
    window.setTimeout(function () {
      if (line.parentNode) line.parentNode.removeChild(line);
      if (!doc.querySelector("[data-cart-line]")) window.location.reload();
    }, 260);
  }

  function initAddToCart() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("form[data-add-to-cart]"),
      function (form) {
        form.addEventListener("submit", function (event) {
          var submitter = event.submitter;
          if (submitter && submitter.value === "buy") return;

          event.preventDefault();
          if (form.getAttribute("data-busy") === "1") return;
          form.setAttribute("data-busy", "1");

          var button =
            submitter || form.querySelector('button[type="submit"]');
          setBusy(button, true);

          postForm(form, submitter)
            .then(function (data) {
              updateCartCount(data.cart_count);
              showToast(data.message || "Added to your cart.", "success");
            })
            .catch(function (error) {
              showToast(error.message, "error");
            })
            .finally(function () {
              form.removeAttribute("data-busy");
              setBusy(button, false);
            });
        });
      }
    );
  }

  function initCartForms() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-cart-line-form]"),
      function (form) {
        form.addEventListener("submit", function (event) {
          event.preventDefault();
          if (form.getAttribute("data-busy") === "1") return;
          form.setAttribute("data-busy", "1");

          var line = form.closest("[data-cart-line]");
          var buttons = form.querySelectorAll("button");
          Array.prototype.forEach.call(buttons, function (button) {
            button.disabled = true;
          });

          postForm(form, event.submitter)
            .then(function (data) {
              updateCartCount(data.cart_count);
              updateCartSummary(data.subtotal);

              if (data.removed) {
                removeCartLine(line);
                showToast(data.message || "Item removed.", "info");
                return;
              }

              if (line) {
                var total = line.querySelector("[data-line-total]");
                if (total) {
                  total.textContent = formatMoney(data.line_total);
                  total.setAttribute("data-line-total", data.line_total);
                }
                var quantity = line.querySelector("[data-qty-input]");
                if (quantity) quantity.value = data.quantity;
              }
            })
            .catch(function (error) {
              showToast(error.message, "error");
            })
            .finally(function () {
              form.removeAttribute("data-busy");
              Array.prototype.forEach.call(buttons, function (button) {
                button.disabled = false;
              });
            });
        });
      }
    );

    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-remove-item]"),
      function (form) {
        form.addEventListener("submit", function (event) {
          event.preventDefault();
          if (form.getAttribute("data-busy") === "1") return;
          form.setAttribute("data-busy", "1");

          var line = form.closest("[data-cart-line]");

          postForm(form, event.submitter)
            .then(function (data) {
              updateCartCount(data.cart_count);
              updateCartSummary(data.subtotal);
              removeCartLine(line);
              showToast(data.message || "Item removed.", "info");
            })
            .catch(function (error) {
              form.removeAttribute("data-busy");
              showToast(error.message, "error");
            });
        });
      }
    );
  }

  function initQuantitySteppers() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-qty-stepper]"),
      function (stepper) {
        var input = stepper.querySelector("[data-qty-input]");
        if (!input) return;

        var min = parseInt(input.getAttribute("min") || "1", 10);
        var max = parseInt(input.getAttribute("max") || "99", 10);
        var cartForm = input.closest("[data-cart-line-form]");

        Array.prototype.forEach.call(
          stepper.querySelectorAll(".qty-btn"),
          function (button) {
            if (button.type !== "button") return;
            button.addEventListener("click", function () {
              var value = parseInt(input.value || "1", 10) || min;
              value += button.hasAttribute("data-qty-plus") ? 1 : -1;
              input.value = Math.max(min, Math.min(max, value));
              input.dispatchEvent(new Event("change", { bubbles: true }));
            });
          }
        );

        if (cartForm) {
          input.addEventListener("change", function () {
            if (cartForm.getAttribute("data-busy") !== "1") {
              if (cartForm.requestSubmit) cartForm.requestSubmit();
              else cartForm.submit();
            }
          });
        }
      }
    );
  }

  /* ------------------------------------------------------------------
     Product gallery
     ------------------------------------------------------------------ */

  function initGallery() {
    var mainImage = doc.getElementById("productMainImage");
    var thumbs = doc.querySelectorAll("[data-gallery-thumb]");
    if (!mainImage || !thumbs.length) return;

    Array.prototype.forEach.call(thumbs, function (thumb) {
      thumb.addEventListener("click", function () {
        var source = thumb.getAttribute("data-src");
        if (!source) return;
        mainImage.src = source;
        Array.prototype.forEach.call(thumbs, function (other) {
          other.classList.remove("active");
        });
        thumb.classList.add("active");
      });
    });
  }

  /* ------------------------------------------------------------------
     Checkout delivery summary
     ------------------------------------------------------------------ */

  function initDeliveryOptions() {
    var radios = doc.querySelectorAll('input[name="delivery_method"]');
    if (!radios.length) return;

    var summary = doc.querySelector("[data-summary]");
    var addressFields = doc.querySelector("[data-address-fields]");

    function sync() {
      var selected = null;
      Array.prototype.forEach.call(radios, function (radio) {
        if (radio.checked) selected = radio;
      });
      if (!selected) return;

      Array.prototype.forEach.call(
        doc.querySelectorAll("[data-delivery-option]"),
        function (label) {
          label.classList.toggle(
            "is-selected",
            label.getAttribute("data-delivery-option") === selected.value
          );
        }
      );

      if (addressFields) {
        addressFields.classList.toggle(
          "is-hidden",
          selected.value === "PICKUP"
        );
      }

      if (!summary) return;
      var subtotal = Number(summary.getAttribute("data-subtotal") || 0);
      var fee = Number(summary.getAttribute("data-delivery-fee") || 0);
      var threshold = Number(
        summary.getAttribute("data-free-threshold") || 0
      );
      var delivery = 0;
      if (selected.value === "DELIVERY") {
        delivery = threshold && subtotal >= threshold ? 0 : fee;
      }
      var total = subtotal + delivery;

      setText("[data-summary-subtotal]", formatMoney(subtotal));
      setText(
        "[data-summary-delivery]",
        delivery === 0 ? "Free" : formatMoney(delivery)
      );
      setText("[data-summary-total]", formatMoney(total));

      var payButton = doc.querySelector("[data-pay-button]");
      if (payButton) {
        var label = payButton.querySelector(".btn-label");
        if (label) {
          label.innerHTML =
            "Continue to payment   " +
            formatMoney(total) +
            ' <i class="bi bi-arrow-right"></i>';
        }
        payButton.setAttribute("data-total", total);
      }

      var freeNote = doc.querySelector("[data-free-note]");
      if (freeNote && threshold) {
        freeNote.textContent =
          subtotal >= threshold
            ? "Free delivery unlocked."
            : "Add " +
              formatMoney(threshold - subtotal) +
              " more for free delivery.";
      }
    }

    Array.prototype.forEach.call(radios, function (radio) {
      radio.addEventListener("change", sync);
    });
    sync();
  }

  /* ------------------------------------------------------------------
     Header, menu and search
     ------------------------------------------------------------------ */

  function initHeader() {
    var header = doc.getElementById("siteHeader");
    var menuToggle = doc.querySelector("[data-menu-toggle]");
    var searchToggle = doc.querySelector("[data-search-toggle]");
    var searchClose = doc.querySelector("[data-search-close]");
    var searchInput = doc.getElementById("headerSearchInput");

    function closeMenu() {
      body.classList.remove("nav-open");
      if (menuToggle) menuToggle.setAttribute("aria-expanded", "false");
    }

    function closeSearch() {
      body.classList.remove("search-open");
      if (searchToggle) searchToggle.setAttribute("aria-expanded", "false");
    }

    if (menuToggle) {
      menuToggle.addEventListener("click", function () {
        var open = body.classList.toggle("nav-open");
        menuToggle.setAttribute("aria-expanded", String(open));
        if (open) closeSearch();
      });
    }

    if (searchToggle) {
      searchToggle.addEventListener("click", function () {
        var open = body.classList.toggle("search-open");
        searchToggle.setAttribute("aria-expanded", String(open));
        if (open) {
          closeMenu();
          window.setTimeout(function () {
            if (searchInput) searchInput.focus();
          }, 220);
        }
      });
    }

    if (searchClose) searchClose.addEventListener("click", closeSearch);

    doc.addEventListener("keydown", function (event) {
      if (event.key === "Escape") {
        closeMenu();
        closeSearch();
      }
    });

    Array.prototype.forEach.call(
      doc.querySelectorAll("#mainNav .nav-link"),
      function (link) {
        link.addEventListener("click", closeMenu);
      }
    );

    doc.addEventListener("click", function (event) {
      if (
        body.classList.contains("nav-open") &&
        !event.target.closest(".site-nav") &&
        !event.target.closest("[data-menu-toggle]")
      ) {
        closeMenu();
      }
    });

    if (header) {
      var onScroll = function () {
        header.classList.toggle("scrolled", window.scrollY > 12);
      };
      window.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }
  }

  /* ------------------------------------------------------------------
     Flash messages
     ------------------------------------------------------------------ */

  function initFlashMessages() {
    function dismiss(flash) {
      if (!flash || flash.classList.contains("is-leaving")) return;
      flash.classList.add("is-leaving");
      window.setTimeout(function () {
        if (flash.parentNode) flash.parentNode.removeChild(flash);
      }, 320);
    }

    Array.prototype.forEach.call(
      doc.querySelectorAll(".flash-close"),
      function (button) {
        button.addEventListener("click", function () {
          dismiss(button.closest(".flash"));
        });
      }
    );

    window.setTimeout(function () {
      Array.prototype.forEach.call(
        doc.querySelectorAll(".flash"),
        function (flash) {
          dismiss(flash);
        }
      );
    }, 8000);
  }

  /* ------------------------------------------------------------------
     Reveal on scroll
     ------------------------------------------------------------------ */

  function initReveal() {
    var items = doc.querySelectorAll(".reveal");
    if (!items.length) return;

    if (reduceMotion || !("IntersectionObserver" in window)) {
      Array.prototype.forEach.call(items, function (item) {
        item.classList.add("is-visible");
      });
      return;
    }

    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
    );

    Array.prototype.forEach.call(items, function (item) {
      observer.observe(item);
    });
  }

  /* ------------------------------------------------------------------
     Copy, print, confetti
     ------------------------------------------------------------------ */

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      var area = doc.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      doc.body.appendChild(area);
      area.select();
      try {
        doc.execCommand("copy");
        resolve();
      } catch (error) {
        reject(error);
      } finally {
        doc.body.removeChild(area);
      }
    });
  }

  function initCopyButtons() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-copy]"),
      function (button) {
        button.addEventListener("click", function () {
          var value = button.getAttribute("data-copy") || "";
          copyText(value)
            .then(function () {
              showToast("Copied to clipboard.", "success");
            })
            .catch(function () {
              showToast("Couldn't copy automatically   please select it.", "error");
            });
        });
      }
    );
  }

  function initPrintButtons() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-print]"),
      function (button) {
        button.addEventListener("click", function () {
          window.print();
        });
      }
    );
  }

  function initConfetti() {
    var container = doc.getElementById("confetti");
    if (!container || reduceMotion) return;

    var colors = ["#f4551d", "#ffd166", "#1f7a55", "#fffaf0", "#26303d"];
    for (var i = 0; i < 70; i += 1) {
      var piece = doc.createElement("span");
      piece.className = "confetti-piece";
      piece.style.left = Math.random() * 100 + "%";
      piece.style.background = colors[i % colors.length];
      piece.style.animationDelay = Math.random() * 1.2 + "s";
      piece.style.animationDuration = 3 + Math.random() * 2.6 + "s";
      piece.style.width = 5 + Math.random() * 7 + "px";
      piece.style.height = 8 + Math.random() * 11 + "px";
      piece.style.transform = "rotate(" + Math.random() * 360 + "deg)";
      container.appendChild(piece);
    }

    window.setTimeout(function () {
      container.innerHTML = "";
    }, 7500);
  }

  /* ------------------------------------------------------------------
     Forms
     ------------------------------------------------------------------ */

  function initFormLoadingStates() {
    Array.prototype.forEach.call(
      doc.querySelectorAll(
        "[data-payment-form], [data-checkout-form], [data-contact-form]"
      ),
      function (form) {
        form.addEventListener("submit", function () {
          var button = form.querySelector(
            "[data-submit-button], [data-pay-button], button[type='submit']"
          );
          if (button) setBusy(button, true);
        });
      }
    );
  }

  function initAutoSubmit() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-auto-submit]"),
      function (select) {
        select.addEventListener("change", function () {
          var form = select.form;
          if (!form) return;
          if (form.requestSubmit) form.requestSubmit();
          else form.submit();
        });
      }
    );
  }

  function initTrackReference() {
    var input = doc.querySelector(".track-form input[name='reference']");
    if (!input) return;
    input.addEventListener("input", function () {
      var position = input.selectionStart;
      input.value = input.value.toUpperCase();
      try {
        input.setSelectionRange(position, position);
      } catch (error) {
        /* Some input types don't support selection ranges. */
      }
    });
  }

  function initContactSubjects() {
    Array.prototype.forEach.call(
      doc.querySelectorAll("[data-subject-chip]"),
      function (chip) {
        chip.addEventListener("click", function () {
          var input = doc.querySelector("#id_subject");
          if (!input) return;
          input.value = chip.getAttribute("data-subject") || "";
          input.focus();
        });
      }
    );
  }

  /* ------------------------------------------------------------------
     Boot
     ------------------------------------------------------------------ */

  initHeader();
  initFlashMessages();
  initReveal();
  initAddToCart();
  initCartForms();
  initQuantitySteppers();
  initGallery();
  initDeliveryOptions();
  initCopyButtons();
  initPrintButtons();
  initConfetti();
  initFormLoadingStates();
  initAutoSubmit();
  initTrackReference();
  initContactSubjects();
})();
