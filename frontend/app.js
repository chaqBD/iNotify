function splitList(value) {
  return value.split(",").map((s) => s.trim()).filter(Boolean);
}

function splitLines(value) {
  return value.split("\n").map((s) => s.trim()).filter(Boolean);
}

document.getElementById("subscribe-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const status = document.getElementById("subscribe-status");
  status.textContent = "Saving...";

  const sources = Array.from(document.querySelectorAll(".checkbox input:checked")).map((el) => el.value);

  const payload = {
    email: document.getElementById("email").value,
    domain: document.getElementById("domain").value,
    keywords: splitList(document.getElementById("keywords").value),
    exclude_terms: splitList(document.getElementById("exclude").value),
    seed_papers: splitLines(document.getElementById("seeds").value),
    sources,
    frequency: document.getElementById("frequency").value,
  };

  try {
    const resp = await fetch("/api/subscribe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) throw new Error((await resp.json()).detail || "Failed to save");
    status.textContent = "Saved. Alerts will run " + payload.frequency + ".";
    document.getElementById("lookup-email").value = payload.email;
    loadItems(payload.email);
  } catch (err) {
    status.textContent = "Error: " + err.message;
  }
});

document.getElementById("lookup-btn").addEventListener("click", () => {
  const email = document.getElementById("lookup-email").value;
  if (email) loadItems(email);
});

document.getElementById("run-now-btn").addEventListener("click", async () => {
  const email = document.getElementById("lookup-email").value;
  const status = document.getElementById("run-status");
  if (!email) {
    status.textContent = "Enter an email first.";
    return;
  }
  status.textContent = "Running...";
  try {
    const resp = await fetch(`/api/run?email=${encodeURIComponent(email)}`, { method: "POST" });
    if (!resp.ok) throw new Error((await resp.json()).detail || "Run failed");
    const data = await resp.json();
    status.textContent = `Done: ${data.result.new_items} new item(s) found.`;
    loadItems(email);
  } catch (err) {
    status.textContent = "Error: " + err.message;
  }
});

async function loadItems(email) {
  const list = document.getElementById("items-list");
  list.innerHTML = "<li>Loading...</li>";
  try {
    const resp = await fetch(`/api/items?email=${encodeURIComponent(email)}`);
    if (!resp.ok) throw new Error((await resp.json()).detail || "Not found");
    const items = await resp.json();
    list.innerHTML = "";
    if (items.length === 0) {
      list.innerHTML = "<li>No items yet.</li>";
      return;
    }
    for (const it of items) {
      list.appendChild(renderItem(it));
    }
  } catch (err) {
    list.innerHTML = `<li>Error: ${err.message}</li>`;
  }
}

function renderItem(it) {
  const li = document.createElement("li");
  li.className = "item";
  const scoreLabel = it.llm_score != null ? `${it.llm_score}/100` : `match ${(it.keyword_score || 0).toFixed(2)}`;
  li.innerHTML = `
    <a href="${it.url || "#"}" target="_blank" rel="noopener">${escapeHtml(it.title)}</a>
    <div class="meta">${escapeHtml(it.venue || it.source.toUpperCase())} &middot; ${escapeHtml(it.published_date || "")} &middot; <span class="score">${scoreLabel}</span></div>
    ${it.reason ? `<div class="reason">${escapeHtml(it.reason)}</div>` : ""}
    <div class="fb">
      <button data-relevant="1">Relevant</button>
      <button data-relevant="0">Not relevant</button>
    </div>
  `;
  li.querySelectorAll(".fb button").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ item_id: it.id, relevant: btn.dataset.relevant === "1" }),
      });
      li.querySelectorAll(".fb button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });
  return li;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}
