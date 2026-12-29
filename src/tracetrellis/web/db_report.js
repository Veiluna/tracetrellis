// The document is complete without JavaScript. Enhance the existing text in place.
document.documentElement.classList.add("interactive");
document.querySelector("#print").addEventListener("click", () => window.print());

if (document.querySelector("#listing")) {
  const search = document.querySelector("input");
  const filters = document.querySelectorAll("#filters button");
  const empty = document.querySelector("#empty");
  const count = document.querySelector("#count");
  const entries = Array.from(document.querySelectorAll("tbody tr"), row => {
    const button = row.querySelector("button");
    const article = document.getElementById(button.getAttribute("aria-controls"));
    return { row, button, article, text: button.textContent.toLowerCase() };
  });
  let selected;
  let filter = "all";

  function updatePlot() {
    if (!selected) return;
    const plot = selected.article.querySelector(".plot");
    const scrollable = plot.scrollHeight > plot.clientHeight;
    plot.tabIndex = scrollable ? 0 : -1;
    selected.article.querySelector(".hint").hidden = !scrollable;
  }

  function show(entry) {
    if (selected) {
      selected.article.classList.remove("selected");
      selected.button.removeAttribute("aria-current");
    }
    selected = entry;
    if (!entry) return;
    entry.button.setAttribute("aria-current", "true");
    entry.article.classList.add("selected");
    updatePlot();
  }

  function apply() {
    const query = search.value.trim().toLowerCase();
    const visible = entries.filter(({ row, text }) => {
      const match = filter === "all" || row.classList.contains(filter)
        || (filter === "changed" && row.dataset.changed === "1");
      row.hidden = !match || !text.includes(query);
      return !row.hidden;
    });
    filters.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.filter === filter)));
    count.textContent = visible.length + " / " + entries.length;
    empty.hidden = visible.length !== 0;
    if (!selected || selected.row.hidden) show(visible[0]);
  }

  entries.forEach(entry => entry.row.addEventListener("click", () => {
    show(entry);
    entry.article.querySelector("h2").focus({ preventScroll: true });
    entry.article.scrollIntoView({ block: "nearest" });
  }));
  filters.forEach(b => b.addEventListener("click", () => {
    filter = b.dataset.filter;
    apply();
  }));
  empty.querySelector("button").addEventListener("click", () => {
    filter = "all";
    search.value = "";
    apply();
    search.focus();
  });
  search.addEventListener("input", apply);
  window.addEventListener("resize", updatePlot);
  apply();
}
