(() => {
  const root = document.documentElement;
  const key = "hbntory.theme";

  function readTheme() {
    try {
      return localStorage.getItem(key) === "dark" ? "dark" : "light";
    } catch {
      return "light";
    }
  }

  root.dataset.theme = readTheme();

  document.addEventListener("DOMContentLoaded", () => {
    const toggle = document.querySelector(".theme-toggle");

    function applyTheme(theme) {
      const dark = theme === "dark";
      root.dataset.theme = dark ? "dark" : "light";
      toggle.setAttribute("aria-pressed", String(dark));
      toggle.title = dark ? "Switch to light mode" : "Switch to dark mode";
    }

    applyTheme(root.dataset.theme);
    toggle.hidden = false;

    toggle.addEventListener("click", () => {
      applyTheme(root.dataset.theme === "dark" ? "light" : "dark");
      try {
        localStorage.setItem(key, root.dataset.theme);
      } catch {
        // The selected theme still applies when storage is blocked.
      }
    });

    window.addEventListener("storage", (event) => {
      if (event.key === key || event.key === null) applyTheme(readTheme());
    });
  });
})();
