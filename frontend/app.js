const API = "";
let currentUser = null;
let casesData = [];
let skinsData = [];
let inventoryData = [];

const $ = (selector) => document.querySelector(selector);
const money = (value) => new Intl.NumberFormat("ru-RU", {maximumFractionDigits: 0}).format(Number(value || 0)) + " ₽";
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
const toast = (message) => {
  const node = $("#toast"); node.textContent = message; node.classList.add("show");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => node.classList.remove("show"), 2800);
};
async function api(path, options = {}) {
  const response = await fetch(API + path, {headers: {"Content-Type":"application/json", ...(options.headers || {})}, ...options});
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Ошибка запроса к API");
  return data;
}
async function ensureUser() {
  const saved = localStorage.getItem("idrop_user");
  if (saved) {
    try { currentUser = JSON.parse(saved); const check = await api("/api/users/" + currentUser.id); currentUser = check; }
    catch { currentUser = null; localStorage.removeItem("idrop_user"); }
  }
  if (!currentUser) {
    const suffix = Math.random().toString(36).slice(2, 8);
    currentUser = await api("/api/users", {method:"POST", body:JSON.stringify({username:"player_"+suffix,email:"player_"+suffix+"@idrop.demo"})});
    localStorage.setItem("idrop_user", JSON.stringify(currentUser));
  }
  $("#profileName").textContent = currentUser.username;
  $("#inventoryUser").textContent = currentUser.username;
  $("#inventoryMeta").textContent = "ID пользователя: " + currentUser.id;
  $(".avatar").textContent = currentUser.username.slice(0,1).toUpperCase();
}
function navigate(page) {
  document.querySelectorAll(".page").forEach(node => node.classList.toggle("active", node.id === "page-" + page));
  document.querySelectorAll(".nav-link").forEach(node => node.classList.toggle("active", node.dataset.page === page));
  window.scrollTo({top:0, behavior:"smooth"});
  if (page === "inventory") loadInventory();
}
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-page]");
  if (link) { event.preventDefault(); navigate(link.dataset.page); }
});
function caseMarkup(item) {
  return `<article class="case-card"><div class="case-visual"><div class="case-glint"></div><div class="case-box"></div></div><h3>${escapeHtml(item.name)}</h3><div class="case-meta"><span>STANDARD DROP</span><span class="case-price">${money(item.price_rub)}</span></div><button class="btn btn-primary" data-open-case="${item.id}">Открыть кейс <span>↗</span></button></article>`;
}
async function loadCases() {
  try {
    casesData = await api("/api/cases");
    $("#caseCount").textContent = casesData.length;
    $("#homeCases").innerHTML = casesData.map(caseMarkup).join("");
    $("#allCases").innerHTML = casesData.map(caseMarkup).join("");
  } catch (error) {
    $("#homeCases").innerHTML = $("#allCases").innerHTML = '<div class="empty-state">Не удалось загрузить кейсы: '+escapeHtml(error.message)+'</div>';
  }
}
function skinMarkup(item, owned = false) {
  const symbol = /karambit|knife/i.test(item.name) ? "✦" : /awp|m4|ak-/i.test(item.name) ? "⌁" : "◈";
  return `<article class="skin-card"><div class="skin-art">${symbol}</div><h3>${escapeHtml(owned ? (item.skin_name || item.name) : item.name)}</h3><div class="skin-bottom"><span>${money(item.price)}</span><span class="skin-tag">${owned ? "IN INVENTORY" : "CS2 ITEM"}</span></div></article>`;
}
async function loadSkins() {
  try {
    skinsData = await api("/api/skins");
    $("#skinCount").textContent = skinsData.length;
    renderSkins();
  } catch(error) {
    $("#skinGrid").innerHTML = '<div class="empty-state">Не удалось загрузить каталог: '+escapeHtml(error.message)+'</div>';
  }
}
function renderSkins() {
  const query = ($("#skinSearch").value || "").trim().toLowerCase();
  const filtered = skinsData.filter(item => item.name.toLowerCase().includes(query));
  $("#skinResultCount").textContent = filtered.length + " предметов";
  $("#skinGrid").innerHTML = filtered.length ? filtered.map(item => skinMarkup(item)).join("") : '<div class="empty-state">Ничего не найдено.</div>';
}
async function loadInventory() {
  if (!currentUser) return;
  try {
    inventoryData = await api("/api/inventory/" + currentUser.id);
    $("#inventoryCount").textContent = inventoryData.length;
    $("#inventoryGrid").innerHTML = inventoryData.length ? inventoryData.map(item => skinMarkup(item, true)).join("") : '<div class="empty-state">Пока пусто. Открой кейс, чтобы получить первый предмет.</div>';
  } catch(error) {
    $("#inventoryGrid").innerHTML = '<div class="empty-state">Не удалось загрузить инвентарь: '+escapeHtml(error.message)+'</div>';
  }
}
let activeOpening = false;
async function openCase(caseId) {
  if (activeOpening) return;
  activeOpening = true;
  const modal = $("#dropModal");
  $("#modalTitle").textContent = "Открываем кейс…";
  $("#dropResult").classList.remove("show");
  $("#modalDone").classList.remove("ready");
  $("#modalDone").textContent = "Открываем…";
  $("#rouletteTrack").classList.remove("spinning");
  $("#rouletteTrack").innerHTML = Array.from({length:12},(_,i)=>'<div class="roulette-tile">'+["IDROP","CS2","DROP","✦","SKIN","★"][i%6]+"</div>").join("");
  modal.classList.add("open"); modal.setAttribute("aria-hidden","false");
  try {
    const result = await api("/api/cases/"+caseId+"/open", {method:"POST", body:JSON.stringify({user_id:currentUser.id})});
    $("#rouletteTrack").offsetWidth;
    $("#rouletteTrack").classList.add("spinning");
    setTimeout(() => {
      $("#modalTitle").textContent = "ТВОЙ DROP";
      $("#dropName").textContent = result.reward.name;
      $("#dropPrice").textContent = money(result.reward.price_rub);
      $("#dropTier").textContent = "Редкость: " + result.tier + " · Шанс: " + result.chance_percent + "% · Результат: " + (result.net_result_rub >= 0 ? "+" : "") + money(result.net_result_rub);
      $("#dropResult").classList.add("show");
      $("#modalDone").classList.add("ready"); $("#modalDone").textContent = "Забрать предмет";
      loadInventory(); toast("Предмет добавлен в инвентарь");
      activeOpening = false;
    }, 2550);
  } catch(error) {
    $("#modalTitle").textContent = "Не удалось открыть кейс";
    $("#dropName").textContent = error.message;
    $("#dropPrice").textContent = "Проверь пользователя и каталог наград.";
    $("#dropTier").textContent = "";
    $("#dropResult").classList.add("show");
    $("#modalDone").classList.add("ready"); $("#modalDone").textContent = "Закрыть";
    activeOpening = false;
  }
}
document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-open-case]");
  if (button) openCase(button.dataset.openCase);
});
function closeModal() {
  $("#dropModal").classList.remove("open"); $("#dropModal").setAttribute("aria-hidden","true"); activeOpening = false;
}
$("#closeModal").addEventListener("click", closeModal);
$("#modalDone").addEventListener("click", closeModal);
$("#dropModal").addEventListener("click", (event) => { if (event.target === $("#dropModal")) closeModal(); });
$("#skinSearch").addEventListener("input", renderSkins);
$("#refreshInventory").addEventListener("click", loadInventory);
$("#profileButton").addEventListener("click", () => { navigate("inventory"); });
async function init() {
  try {
    await ensureUser();
    await Promise.all([loadCases(), loadSkins()]);
    await loadInventory();
  } catch(error) {
    toast("Не удалось подключиться: " + error.message);
    $("#profileName").textContent = "API недоступен";
  }
}
init();
