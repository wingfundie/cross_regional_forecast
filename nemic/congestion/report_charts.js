(() => {
  const config = { responsive: true, displaylogo: false, displayModeBar: true,
    doubleClick: "reset", modeBarButtonsToRemove: ["lasso2d", "select2d"] };
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const chart = entry.target.querySelector(".interactive-exhibit");
      observer.unobserve(entry.target);
      const { data, layout } = JSON.parse(chart.querySelector("script").textContent);
      Plotly.newPlot(chart, data, layout, config).then(() => {
        chart.classList.add("ready");
      });
    }
  }, { rootMargin: "350px" });
  for (const chart of document.querySelectorAll(".interactive-exhibit")) observer.observe(chart.closest("figure"));
})();
