document.addEventListener("DOMContentLoaded", () => {
  const loader = document.getElementById("loadingScreen");
  if (loader) setTimeout(() => loader.classList.add("hidden"), 1900);

  const themeToggle = document.getElementById("themeToggle");
  if (localStorage.getItem("healthcare-theme") === "dark") document.body.classList.add("dark");
  themeToggle?.addEventListener("click", () => {
    document.body.classList.toggle("dark");
    localStorage.setItem("healthcare-theme", document.body.classList.contains("dark") ? "dark" : "light");
  });

  document.getElementById("sidebarToggle")?.addEventListener("click", () => {
    document.getElementById("sidebar")?.classList.toggle("open");
  });

  document.querySelectorAll(".delete-form").forEach(form => {
    form.addEventListener("submit", event => {
      if (!window.confirm("Delete this survey record? This action cannot be undone.")) event.preventDefault();
    });
  });

  document.getElementById("clearSurvey")?.addEventListener("click", () => {
    setTimeout(() => document.querySelectorAll(".choice-row input").forEach(i => i.checked = false), 0);
  });

  const colors = ["#13a78e","#172b3a","#67b9ab","#efb15c","#668fb3","#9bb8b3"];
  if (window.Chart) {
    if (window.ChartDataLabels) Chart.register(window.ChartDataLabels);
    const renderChart = (canvas, type, rawData, dashboard = false) => {
      const total = rawData.values.reduce((sum, value) => sum + value, 0);
      if (!total) return;
      const labels = rawData.labels.map(label =>
        type === "bar" ? label.replace(" (", "\n(") : label
      );
      const horizontal = type === "bar";
      const barBackground = dashboard && canvas.id === "exerciseChart"
        ? "#13a78e"
        : colors;
      const dataset = {
        data: rawData.values,
        backgroundColor: barBackground,
        borderRadius: type === "bar" ? 6 : 0,
        borderWidth: type === "doughnut" || type === "pie" ? 3 : 0,
        borderColor: "#fff",
        maxBarThickness: 26,
      };
      const options = {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: horizontal ? "y" : "x",
        layout: {padding: {right: horizontal ? 26 : 4}},
        plugins: {
          legend: {
            display: !horizontal,
            position: "bottom",
            labels: {
              boxWidth: 9,
              boxHeight: 9,
              padding: 12,
              font: {size: 10},
              generateLabels(chart) {
                return rawData.labels.map((label, index) => {
                  const value = rawData.values[index] || 0;
                  const share = total ? Math.round(value * 100 / total) : 0;
                  return {
                    text: `${label} — ${value} (${share}%)`,
                    fillStyle: colors[index % colors.length],
                    strokeStyle: "#fff",
                    lineWidth: 2,
                    hidden: chart.getDataVisibility(index) === false,
                    index,
                  };
                });
              },
            },
          },
          tooltip: {
            callbacks: {
              label(context) {
                const value = context.parsed.x ?? context.parsed.y ?? context.raw;
                const share = total ? (value * 100 / total).toFixed(1) : "0.0";
                return ` ${value} responses (${share}%)`;
              },
            },
          },
          datalabels: {
            display: context => {
              if (!window.ChartDataLabels) return false;
              if (horizontal) return true;
              return total > 0 && context.dataset.data[context.dataIndex] / total >= 0.08;
            },
            formatter(value) {
              return horizontal ? value : `${Math.round(value * 100 / total)}%`;
            },
            color: horizontal ? "#40545d" : "#fff",
            anchor: horizontal ? "end" : "center",
            align: horizontal ? "end" : "center",
            offset: horizontal ? 3 : 0,
            clamp: true,
            font: {weight: "700", size: 10},
          },
        },
      };
      if (horizontal) {
        options.scales = {
          x: {
            beginAtZero: true,
            grid: {color: "rgba(120,140,145,.13)"},
            ticks: {precision: 0, font: {size: 9}},
            title: {display: true, text: "Number of responses", color: "#7b8b94", font: {size: 9}},
          },
          y: {grid: {display: false}, ticks: {font: {size: 9}}},
        };
      } else {
        options.cutout = type === "doughnut" ? "62%" : 0;
      }
      new Chart(canvas, {type, data: {labels, datasets: [dataset]}, options});
    };

    ["ageChart", "awarenessChart", "exerciseChart"].forEach(id => {
      const canvas = document.getElementById(id);
      if (canvas) {
        const type = id === "awarenessChart" ? "doughnut" : "bar";
        renderChart(canvas, type, JSON.parse(canvas.dataset.values), true);
      }
    });
    document.querySelectorAll(".analytics-chart").forEach(canvas => {
      const d = JSON.parse(canvas.dataset.values);
      renderChart(canvas, canvas.dataset.chart, d);
    });
  }

  setTimeout(() => document.querySelectorAll(".toast-message").forEach(t => t.remove()), 5000);
});
