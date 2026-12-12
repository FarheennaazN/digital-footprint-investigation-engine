document.addEventListener("DOMContentLoaded", () => {
  const select = document.getElementById("report-inv-select");
  select?.addEventListener("change", () => {
    const id = select.value;
    if (id) {
      window.location.href = `/reports?investigation_id=${encodeURIComponent(id)}`;
    }
  });
});
