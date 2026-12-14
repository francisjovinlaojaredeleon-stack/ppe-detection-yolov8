const $ = (s) => document.querySelector(s);
const stage = $("#stage"), fileInput = $("#file"), preview = $("#preview");
const runBtn = $("#run"), saveLink = $("#save");
let currentFile = null;

/* ---------- choosing an image ---------- */
function setFile(file) {
  if (!file || !file.type.startsWith("image/")) return;
  currentFile = file;
  preview.src = URL.createObjectURL(file);
  preview.hidden = false;
  $("#empty").hidden = true;
  stage.classList.add("has-image");
  runBtn.disabled = false;
  $("#change").hidden = false;
  saveLink.hidden = true;
  resetReport();
}

stage.addEventListener("click", () => { if (!stage.classList.contains("has-image")) fileInput.click(); });
$("#change").addEventListener("click", () => fileInput.click());
stage.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); } });
fileInput.addEventListener("change", () => setFile(fileInput.files[0]));
["dragenter", "dragover"].forEach((t) => stage.addEventListener(t, (e) => { e.preventDefault(); stage.classList.add("dragging"); }));
["dragleave", "drop"].forEach((t) => stage.addEventListener(t, (e) => { e.preventDefault(); stage.classList.remove("dragging"); }));
stage.addEventListener("drop", (e) => setFile(e.dataTransfer.files[0]));
document.addEventListener("paste", (e) => {
  const item = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith("image/"));
  if (item) setFile(item.getAsFile());
});

$("#conf").addEventListener("input", (e) => { $("#confOut").textContent = Number(e.target.value).toFixed(2); });

/* ---------- running detection ---------- */
runBtn.addEventListener("click", async () => {
  if (!currentFile) return;
  const form = new FormData();
  form.append("image", currentFile);
  form.append("conf", $("#conf").value);
  document.querySelectorAll('input[name="required"]:checked').forEach((c) => form.append("required", c.value));

  runBtn.disabled = true;
  $("#busy").hidden = false;
  try {
    const res = await fetch("/api/detect", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Something went wrong.");
    showResult(data);
  } catch (err) {
    showError(err.message);
  } finally {
    $("#busy").hidden = true;
    runBtn.disabled = false;
  }
});

/* ---------- drawing the report ---------- */
function setVerdict(kind, title, sub) {
  const v = $("#verdict");
  v.className = "verdict " + kind;
  $("#verdictTitle").textContent = title;
  $("#verdictSub").textContent = sub;
}

function resetReport() {
  setVerdict("idle", "Ready to check", "Press Check PPE to analyze this photo.");
  $("#workers").replaceChildren();
  $("#counts").hidden = true;
  $("#timing").hidden = true;
}

function showError(msg) {
  setVerdict("warn", "Could not check the photo", msg);
}

function showResult(d) {
  preview.src = d.image;
  saveLink.href = d.image;
  saveLink.hidden = false;

  const total = d.workers.length;
  const bad = d.workers.filter((w) => !w.ok).length;
  if (total === 0) {
    setVerdict("warn", "No workers found", "Try a lower confidence, or a photo where people are clearly visible.");
  } else if (bad === 0) {
    setVerdict("pass", total === 1 ? "Worker is compliant" : `All ${total} workers are compliant`,
      "Required gear was found on everyone detected.");
  } else {
    setVerdict("fail", bad === 1 ? "1 worker is missing PPE" : `${bad} workers are missing PPE`,
      `${total - bad} of ${total} workers are compliant.`);
  }

  const list = $("#workers");
  list.replaceChildren();
  d.workers.forEach((w) => {
    const li = document.createElement("li");
    li.className = w.ok ? "ok" : "bad";

    const name = document.createElement("div");
    name.className = "name";
    const label = document.createElement("span");
    label.textContent = `Worker ${w.id}`;
    const status = document.createElement("span");
    status.className = w.ok ? "ok" : "bad";
    status.textContent = w.ok ? "Compliant" : "Missing " + w.missing.join(", ");
    name.append(label, status);

    const gear = document.createElement("div");
    gear.className = "gear";
    ["helmet", "vest", "boots"].forEach((item) => {
      const chip = document.createElement("span");
      const needed = d.required.includes(item);
      chip.textContent = item[0].toUpperCase() + item.slice(1);
      chip.className = !needed ? "skip" : w.found[item] ? "yes" : "no";
      gear.append(chip);
    });
    li.append(name, gear);
    list.append(li);
  });

  $("#cPerson").textContent = d.counts.person;
  $("#cHelmet").textContent = d.counts.helmet;
  $("#cVest").textContent = d.counts.vest;
  $("#cBoots").textContent = d.counts.boots;
  $("#counts").hidden = false;

  const t = $("#timing");
  t.textContent = `Detection took ${d.ms} ms.`;
  t.hidden = false;
}
