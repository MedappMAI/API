const form = document.querySelector("#checker");
const drugs = document.querySelector("#drugs");
const addButton = document.querySelector("#add-drug");
const submitButton = document.querySelector("#submit");
const rowTemplate = document.querySelector("#drug-row");
const status = document.querySelector("#status");
const results = document.querySelector("#results");
const resultContent = document.querySelector("#result-content");
const limit = 50;
let catalogRequest;
let nextListId = 0;

function loadCatalog() {
  catalogRequest ??= fetch(form.dataset.catalogUrl)
    .then(response => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    })
    .then(objects => objects.filter(object => object.type === "substance")
      .sort((a, b) => a.name.localeCompare(b.name, "ru")))
    .catch(() => {
      catalogRequest = undefined;
      return [];
    });
  return catalogRequest;
}

function attachAutocomplete(input, list) {
  list.id = `drug-suggestions-${++nextListId}`;
  input.setAttribute("aria-controls", list.id);
  let matches = [];
  let active = -1;
  let revision = 0;

  function close() {
    revision++;
    matches = [];
    active = -1;
    list.replaceChildren();
    list.hidden = true;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  function select(index) {
    const drug = matches[index];
    input.value = drug.name;
    input.dataset.substanceId = drug.id;
    close();
  }

  input.addEventListener("focus", loadCatalog);
  input.addEventListener("blur", close);
  input.addEventListener("input", async () => {
    input.setCustomValidity("");
    delete input.dataset.substanceId;
    close();
    const query = input.value.trim().toLocaleLowerCase("ru");
    if (query.length < 2) return;
    const requestedRevision = revision;
    const catalog = await loadCatalog();
    if (revision !== requestedRevision || document.activeElement !== input) return;
    matches = catalog.filter(drug => drug.name.toLocaleLowerCase("ru").startsWith(query))
      .slice(0, 8);
    matches.forEach((drug, index) => {
      const option = document.createElement("li");
      option.id = `${list.id}-${index}`;
      option.setAttribute("role", "option");
      option.setAttribute("aria-selected", "false");
      option.textContent = drug.name;
      option.addEventListener("mousedown", event => event.preventDefault());
      option.addEventListener("click", () => select(index));
      list.append(option);
    });
    list.hidden = !matches.length;
    input.setAttribute("aria-expanded", String(!list.hidden));
  });

  input.addEventListener("keydown", event => {
    if (event.isComposing) return;
    if (event.key === "Escape") {
      if (!list.hidden) event.preventDefault();
      close();
    } else if (!list.hidden && ["ArrowDown", "ArrowUp"].includes(event.key)) {
      event.preventDefault();
      const direction = event.key === "ArrowDown" ? 1 : -1;
      active = active === -1 && direction === -1
        ? matches.length - 1 : (active + direction + matches.length) % matches.length;
      [...list.children].forEach((option, index) => {
        option.setAttribute("aria-selected", String(index === active));
      });
      const option = list.children[active];
      input.setAttribute("aria-activedescendant", option.id);
      option.scrollIntoView({ block: "nearest" });
    } else if (event.key === "Enter" && active !== -1) {
      event.preventDefault();
      select(active);
    }
  });
}

function updateRows() {
  const rows = [...drugs.children];
  rows.forEach((row, index) => {
    const label = `Препарат ${index + 1}`;
    row.querySelector("span").textContent = label;
    const remove = row.querySelector("button");
    remove.setAttribute("aria-label", `Удалить препарат ${index + 1}`);
    remove.hidden = rows.length === 1;
  });
  addButton.disabled = rows.length >= limit;
}

function addDrug(focus = false) {
  const row = rowTemplate.content.firstElementChild.cloneNode(true);
  const input = row.querySelector("input");
  input.placeholder = drugs.children.length ? "Например, Варфарин" : "Например, Ибупрофен";
  attachAutocomplete(input, row.querySelector(".suggestions"));
  row.querySelector("button").addEventListener("click", () => {
    const nextRow = row.nextElementSibling ?? row.previousElementSibling;
    row.remove();
    updateRows();
    nextRow?.querySelector("input").focus();
  });
  drugs.append(row);
  updateRows();
  if (focus) input.focus();
}

function readList(id) {
  return document.getElementById(id).value.split(",").map(value => value.trim()).filter(Boolean);
}

function addGroup(title, entries) {
  if (!entries.length) return;
  const group = document.createElement("div");
  group.className = "result-group";
  const heading = document.createElement("h3");
  heading.textContent = title;
  const list = document.createElement("ul");
  for (const [label, detail] of entries) {
    const item = document.createElement("li");
    item.textContent = label;
    if (detail) {
      const description = document.createElement("p");
      description.textContent = detail;
      item.append(description);
    }
    list.append(item);
  }
  group.append(heading, list);
  resultContent.append(group);
}

function showResults(result) {
  resultContent.replaceChildren();
  if (result.drugs.length && !result.interactions.length && !result.allergy_alerts.length) {
    const message = document.createElement("p");
    message.textContent =
      "Для распознанных препаратов взаимодействия и совпадения с аллергенами не найдены.";
    resultContent.append(message);
  }
  addGroup("Взаимодействия", result.interactions.map(match => [
    `${match.first_object.name} + ${match.second_object.name}`,
    [
      `Значимость: ${match.interaction.level}`,
      match.interaction.comment,
      ...match.patient_reasons,
    ].filter(Boolean).join(" · "),
  ]));
  addGroup("Предупреждения об аллергии", result.allergy_alerts.map(alert => [
    `${alert.drug.name} — ${alert.allergen.name}`,
  ]));
  addGroup("Не удалось распознать", result.unmapped.map(item => [
    item.value,
    item.field.startsWith("items[") ? "Препарат" : "Аллерген",
  ]));
  addGroup("Проверенные препараты", result.drugs.map(drug => [drug.name]));
  results.hidden = false;
  document.querySelector("#results-title").focus();
}

addDrug();
addButton.addEventListener("click", () => addDrug(true));

form.addEventListener("submit", async event => {
  event.preventDefault();
  results.hidden = true;
  status.textContent = "";
  const inputs = [...drugs.querySelectorAll("input")];
  const blank = inputs.find(input => !input.value.trim());
  if (blank) {
    blank.setCustomValidity("Введите название препарата.");
    blank.reportValidity();
    return;
  }

  const icd10 = readList("icd10").map(code => code.toUpperCase());
  const allergies = readList("allergies");
  if (icd10.some(code => !/^[A-Z][0-9]{2}(\.[0-9]{1,2})?$/.test(code))) {
    status.textContent = "Проверьте формат кодов МКБ-10. Пример: K25 или E11.9.";
    document.querySelector("#icd10").focus();
    return;
  }
  if (icd10.length > limit || allergies.length > limit) {
    status.textContent = "Укажите до 50 диагнозов и до 50 аллергенов.";
    return;
  }

  const payload = {
    items: inputs.map(input => input.dataset.substanceId
      ? { substance_id: Number(input.dataset.substanceId) }
      : { text: input.value.trim() }),
  };
  if (icd10.length || allergies.length) payload.patient = { icd10, allergies };

  submitButton.disabled = true;
  status.textContent = "Выполняется проверка…";
  try {
    const response = await fetch(form.action, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (response.status === 422) {
      status.textContent = "Сервер не принял данные. Проверьте заполненные поля.";
      return;
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    showResults(await response.json());
    status.textContent = "";
  } catch {
    status.textContent = "Не удалось выполнить проверку. Попробуйте ещё раз.";
  } finally {
    submitButton.disabled = false;
  }
});
