const cards = document.querySelectorAll(".card");
const shoeSelect = document.querySelector('select[name="shoe"]');

function highlight() {
  cards.forEach(c => c.classList.toggle("selected", c.dataset.shoe === shoeSelect.value));
}

document.querySelectorAll("[data-filter]").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelectorAll("[data-filter]").forEach(b => b.classList.toggle("active", b === button));
    cards.forEach(c => {
      c.hidden = button.dataset.filter !== "All" && c.dataset.category !== button.dataset.filter;
    });
  });
});

cards.forEach(card => card.addEventListener("click", () => {
  shoeSelect.value = card.dataset.shoe;
  highlight();
  document.getElementById("booking").scrollIntoView({ behavior: "smooth" });
}));
shoeSelect.addEventListener("change", highlight);
highlight();

const result = document.getElementById("t-result");
const stages = ["Received", "Confirmed", "Ready for pickup", "Collected"];
let timer;
let latest = 0;

function show(data) {
  const summary = document.createElement("p");
  summary.textContent = `${data.shoe}, ${data.pickup_date}, ${data.time_slot}: ${data.status}`;
  const list = document.createElement("ol");
  list.className = "steps";
  if (data.status !== "Cancelled") {
    stages.forEach((stage, i) => {
      const item = document.createElement("li");
      item.textContent = stage;
      if (i <= stages.indexOf(data.status)) item.className = "done";
      list.append(item);
    });
  }
  result.replaceChildren(summary, list);
}

async function track(id, phone, request) {
  try {
    const response = await fetch("/status", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, phone })
    });
    const data = await response.json();
    if (request !== latest) return;
    if (!response.ok) {
      result.textContent = data.error;
      return;
    }
    show(data);
  } catch {
    if (request !== latest) return;
    result.textContent = "Could not reach the server. Retrying.";
  }
  timer = setTimeout(() => track(id, phone, request), 15000);
}

document.getElementById("tracker").addEventListener("submit", event => {
  event.preventDefault();
  clearTimeout(timer);
  track(document.getElementById("t-id").value, document.getElementById("t-phone").value.trim(), ++latest);
});
