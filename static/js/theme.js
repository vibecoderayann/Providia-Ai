// Providia: light theme locked
(function () {
  document.documentElement.dataset.theme = "light";
  try {
    localStorage.removeItem("providia-theme");
  } catch (_) {}
})();
