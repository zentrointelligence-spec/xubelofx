(() => {
  const nav = document.querySelector("[data-lp-nav]");
  const drawer = document.querySelector("[data-lp-drawer]");
  const openBtn = document.querySelector("[data-lp-menu-open]");
  const closeBtns = document.querySelectorAll("[data-lp-menu-close]");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function setScrolled() {
    if (!nav) return;
    nav.classList.toggle("is-scrolled", window.scrollY > 12);
  }

  function openMenu() {
    if (!drawer || !openBtn) return;
    drawer.hidden = false;
    openBtn.setAttribute("aria-expanded", "true");
    document.body.classList.add("lp-lock");
    const focusable = drawer.querySelector("a,button");
    if (focusable) focusable.focus();
  }

  function closeMenu() {
    if (!drawer || !openBtn) return;
    drawer.hidden = true;
    openBtn.setAttribute("aria-expanded", "false");
    document.body.classList.remove("lp-lock");
    openBtn.focus();
  }

  setScrolled();
  window.addEventListener("scroll", setScrolled, { passive: true });

  if (openBtn) openBtn.addEventListener("click", openMenu);
  closeBtns.forEach((btn) => btn.addEventListener("click", closeMenu));
  if (drawer) {
    drawer.addEventListener("click", (event) => {
      if (event.target === drawer) closeMenu();
    });
  }
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && drawer && !drawer.hidden) closeMenu();
  });

  document.querySelectorAll('a[href^="#"]').forEach((link) => {
    link.addEventListener("click", (event) => {
      const id = link.getAttribute("href");
      if (!id || id === "#") return;
      const target = document.querySelector(id);
      if (!target) return;
      event.preventDefault();
      target.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
      if (drawer && !drawer.hidden) closeMenu();
    });
  });

  if (!reduceMotion && "IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-in");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.14, rootMargin: "0px 0px -40px 0px" }
    );
    document.querySelectorAll(".reveal").forEach((el) => observer.observe(el));
  } else {
    document.querySelectorAll(".reveal").forEach((el) => el.classList.add("is-in"));
  }
})();
