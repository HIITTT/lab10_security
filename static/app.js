"use strict";
// Фронтенд навчального стенду ЛР8.

let token = sessionStorage.getItem("lr8_token") || "";
let me = null;

const $ = (id) => document.getElementById(id);
const say = (msg) => { $("status").textContent = msg; };

async function api(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = "Bearer " + token;
  const res = await fetch(path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new Error((data && data.error) || "HTTP " + res.status);
  return data;
}

function credentials() {
  return { username: $("username").value.trim(), password: $("password").value };
}

async function register() {
  try {
    await api("POST", "/api/register", credentials());
    say("Обліковий запис створено — тепер увійдіть.");
  } catch (e) { say(e.message); }
}

async function login() {
  try {
    const r = await api("POST", "/api/login", credentials());
    token = r.token;
    sessionStorage.setItem("lr8_token", token);
    $("password").value = "";
    say("");
    await refresh();
  } catch (e) { say(e.message); }
}

function logout() {
  token = "";
  me = null;
  sessionStorage.removeItem("lr8_token");
  $("app").hidden = true;
  $("auth").hidden = false;
}

async function refresh() {
  if (!token) return logout();
  try { me = await api("GET", "/api/me"); } catch { return logout(); }
  $("auth").hidden = true;
  $("app").hidden = false;
  $("who").textContent = `${me.username} (id ${me.id}, роль ${me.role})`;
  $("token").value = token;
  await loadOrders();
  // Розділ адміністрування показується лише адміністраторам.
  if (me.role === "admin") await renderAdminPanel();
  else $("admin").hidden = true;
}

function button(text, onClick) {
  const b = document.createElement("button");
  b.textContent = text;
  b.addEventListener("click", onClick);
  return b;
}

async function loadOrders() {
  const list = $("orders");
  list.replaceChildren();
  const orders = await api("GET", "/api/orders");
  if (!orders.length) {
    const li = document.createElement("li");
    li.textContent = "Замовлень поки немає.";
    list.append(li);
  }
  for (const o of orders) {
    const li = document.createElement("li");
    const text = document.createElement("span");
    text.textContent = `№${o.id} · ${o.item} × ${o.qty}`;
    li.append(text, button("Відкрити", () => openOrder(o.id)));
    list.append(li);
  }
}

async function openOrder(id) {
  try {
    const o = await api("GET", `/api/orders/${id}`);
    $("details").hidden = false;
    $("details").textContent = JSON.stringify(o, null, 2);
  } catch (e) { say(e.message); }
}

async function createOrder() {
  try {
    const o = await api("POST", "/api/orders", {
      item: $("item").value, qty: Number($("qty").value), address: $("address").value,
    });
    say(`Створено замовлення №${o.id}.`);
    await loadOrders();
  } catch (e) { say(e.message); }
}

// ---- Адміністрування ----
const adminApi = {
  listUsers: () => api("GET", "/api/admin/users"),
  promote: (id) => api("POST", `/api/admin/users/${id}/promote`),
};

async function renderAdminPanel() {
  const list = $("users");
  list.replaceChildren();
  for (const u of await adminApi.listUsers()) {
    const li = document.createElement("li");
    const text = document.createElement("span");
    text.textContent = `id ${u.id} · ${u.username} · ${u.role}`;
    li.append(text);
    if (u.role !== "admin") {
      li.append(button("Зробити адміністратором", async () => {
        await adminApi.promote(u.id);
        await renderAdminPanel();
      }));
    }
    list.append(li);
  }
  $("admin").hidden = false;
}

$("btn-login").addEventListener("click", login);
$("btn-register").addEventListener("click", register);
$("btn-logout").addEventListener("click", logout);
$("btn-create").addEventListener("click", createOrder);
$("btn-copy").addEventListener("click", () => navigator.clipboard.writeText(token).then(() => say("Токен скопійовано.")));
refresh();
