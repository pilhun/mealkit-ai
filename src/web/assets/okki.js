"use strict";
// 오끼 한 페이지 화면 (12-24 v2)
// 첫 화면에서 끼니 찾기 → 추천 → 담기 → 조리 도우미(👍·FAQ 근거·사진 평가) → FAQ → 매장 지도까지.
// 장바구니·조리 도우미·내 주문은 옆에서 열리는 창, 관리자 기능은 '관리' 창에서 씁니다.

// ── 1. 공통 도구 ───────────────────────────────────────────────
const $ = (id) => document.getElementById(id);
const won = (n) => new Intl.NumberFormat("ko-KR").format(n) + "원";
const spicyNames = ["안 매움", "약간 매움", "매움", "아주 매움"];
const kitsById = new Map();
const rule = { freeShipMin: 30000, shipFee: 3000, kakaoKey: "" };

// 1-1. 글자를 HTML로 해석하지 않고 넣기 위한 코드 (화면 보안)
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function button(text, className, onClick) {
  const node = el("button", text, className);
  node.type = "button";
  if (onClick) node.addEventListener("click", onClick);
  return node;
}

// 1-2. 잠깐 떴다 사라지는 안내를 보여 주기 위한 코드
let toastTimer = 0;
function toast(message) {
  const box = $("toast");
  box.textContent = message;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, 2200);
}

// 1-3. 로그인 상태를 기억하기 위한 변수 (이전 화면과 같은 저장 위치)
let token = sessionStorage.getItem("aichat.accessToken");
const isAdmin = () => Boolean(token) && sessionStorage.getItem("aichat.admin") === "true";

// 1-4. 서버에 요청하고 오류 문장을 꺼내기 위한 코드
async function api(path, method = "GET", payload) {
  const options = { method, headers: {} };
  if (payload !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(payload);
  }
  if (token) options.headers.Authorization = "Bearer " + token;
  const response = await fetch(path, options);
  let data = null;
  try { data = await response.json(); } catch { data = null; }
  if (response.status === 401 && !path.startsWith("/auth/")) {
    logout();
    throw new Error("로그인이 필요합니다. 오른쪽 위 로그인을 눌러 주세요.");
  }
  if (!response.ok) {
    const detail = data && data.detail;
    throw new Error(typeof detail === "string" ? detail : "요청을 처리하지 못했습니다. (" + response.status + ")");
  }
  return data;
}

// 1-5. 상품 사진을 연결하기 위한 변수 (새 상품은 여기에 한 줄 추가)
const kitPhotos = {
  "차돌 된장찌개": "doenjang-jjigae", "우삼겹 숙주볶음": "beef-bean-sprouts", "아이용 순한 짜장": "jajangmyeon",
  "해물 순두부찌개": "sundubu-jjigae", "매콤 닭갈비": "dakgalbi", "버섯 들깨 칼국수": "kalguksu",
  "연어 간장 덮밥": "salmon-rice", "소불고기 전골": "bulgogi-jeongol", "비건 두부 스테이크": "tofu-steak",
  "김치 볶음밥": "kimchi-fried-rice",
};
function photo(kit, withTags) {
  const frame = el("div", "🍲", "photo");
  const file = kitPhotos[kit.name];
  if (file) {
    const image = el("img");
    image.alt = kit.name + "와 비슷한 음식 사진";
    image.loading = "lazy";
    image.width = 640;
    image.height = 480;
    image.addEventListener("error", () => image.remove());
    image.src = "/assets/kits/" + file + ".jpg";
    frame.append(image);
  }
  if (withTags) {
    const tags = el("div", "", "tagline");
    if (kit.cook_min <= 15) tags.append(el("span", "⚡ " + kit.cook_min + "분", "hot"));
    for (const tag of (kit.tags || "").split(",").map((v) => v.trim()).filter(Boolean).slice(0, 2)) tags.append(el("span", tag));
    frame.append(tags);
  }
  return frame;
}
const summary = (kit) => [kit.servings + "인분", kit.cook_min + "분", spicyNames[kit.spicy] ?? ""].join(" · ");
function allergy(kit) {
  const p = el("p", "", "allergy");
  p.append(el("b", "알레르기 "), document.createTextNode((kit.allergens || "").trim() || "표시 없음"));
  return p;
}

// ── 2. 옆 창(서랍)·대화상자 열고 닫기 ───────────────────────────
let openDrawer = null;
function showDrawer(id) {
  if (openDrawer && openDrawer.id !== id) openDrawer.hidden = true;
  openDrawer = $(id);
  openDrawer.hidden = false;
  $("scrim").hidden = false;
  document.body.style.overflow = "hidden";
  const focusable = openDrawer.querySelector("input, select, button:not(.x)");
  if (focusable) setTimeout(() => focusable.focus(), 50);
}
function hideDrawer() {
  if (!openDrawer) return;
  openDrawer.hidden = true;
  openDrawer = null;
  $("scrim").hidden = true;
  document.body.style.overflow = "";
}
$("scrim").addEventListener("click", hideDrawer);
for (const x of document.querySelectorAll(".drawer [data-close]")) x.addEventListener("click", hideDrawer);
document.addEventListener("keydown", (event) => { if (event.key === "Escape" && openDrawer) hideDrawer(); });

// ── 3. 로그인·회원가입 ─────────────────────────────────────────
const loginDialog = $("login");
const loginForm = $("login-form");
let afterLogin = null;

function updateAccount() {
  $("open-account").textContent = token ? "내 주문" : "로그인";
  document.body.classList.toggle("is-admin", isAdmin());
}
function logout() {
  token = null;
  sessionStorage.removeItem("aichat.accessToken");
  sessionStorage.removeItem("aichat.admin");
  updateAccount();
}
function setLoginMode(mode) {
  const signup = mode === "signup";
  loginForm.dataset.mode = mode;
  $("login-title").textContent = signup ? "회원가입" : "로그인";
  $("login-submit").textContent = signup ? "가입하고 시작하기" : "로그인";
  $("login-switch").textContent = signup ? "이미 계정이 있어요. 로그인" : "처음이세요? 회원가입";
  $("signup-note").hidden = !signup;
  loginForm.elements.password.autocomplete = signup ? "new-password" : "current-password";
  $("login-status").textContent = "";
}
function openLogin(mode = "login", help, then) {
  afterLogin = then || null;
  setLoginMode(mode);
  $("login-help").textContent = help || "끼니 찾기와 조리 도우미는 로그인 없이 쓸 수 있어요. 주문할 때만 필요해요.";
  loginDialog.showModal();
}
$("login-switch").addEventListener("click", () => setLoginMode(loginForm.dataset.mode === "signup" ? "login" : "signup"));
$("login-close").addEventListener("click", () => loginDialog.close());
loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!loginForm.reportValidity()) return;
  const status = $("login-status");
  const submit = $("login-submit");
  const signup = loginForm.dataset.mode === "signup";
  submit.disabled = true;
  status.textContent = signup ? "가입하는 중입니다." : "로그인 중입니다.";
  try {
    const result = await api(signup ? "/auth/signup" : "/auth/login", "POST", Object.fromEntries(new FormData(loginForm)));
    token = result.access_token;
    sessionStorage.setItem("aichat.accessToken", token);
    sessionStorage.setItem("aichat.admin", String(Boolean(result.is_admin)));
    loginDialog.close();
    updateAccount();
    toast(signup ? "가입을 환영해요! 🎉" : "로그인했어요.");
    const next = afterLogin;
    afterLogin = null;
    if (next) next();
  } catch (error) {
    if (signup) status.textContent = error.message.startsWith("요청을 처리하지") ? "이메일 형식과 비밀번호(6자 이상)를 확인해 주세요." : error.message;
    else status.textContent = error.message === "Authentication required." ? "이메일과 비밀번호를 확인해 주세요." : "지금 로그인할 수 없습니다. 잠시 뒤 다시 시도해 주세요.";
  } finally {
    loginForm.elements.password.value = "";
    submit.disabled = false;
  }
});
$("open-account").addEventListener("click", () => (token ? openOrders() : openLogin()));
$("logout").addEventListener("click", () => { logout(); hideDrawer(); toast("로그아웃했어요."); });

// ── 4. 메뉴(상품 목록) ─────────────────────────────────────────
const groups = [
  ["전체", () => true],
  ["국물", (k) => (k.tags || "").includes("국물") || /찌개|전골|칼국수/.test(k.name)],
  ["안 매운맛", (k) => k.spicy === 0],
  ["매콤한 맛", (k) => k.spicy >= 2],
  ["15분 이내", (k) => k.cook_min <= 15],
  ["혼밥", (k) => k.servings === 1],
  ["3인 이상", (k) => k.servings >= 3],
];
let group = groups[0];
let sortKey = "kit_id";

function card(kit) {
  const node = el("article", "", "card");
  const body = el("div", "", "card-body");
  const name = el("h3", kit.name);
  const detail = button("자세히", "ghost small", () => openDetail(kit));
  const add = button("담기", "cta small add", (event) => addToCart(kit, event.currentTarget));
  const actions = el("div", "", "card-actions");
  actions.append(add, detail);
  body.append(name, el("p", summary(kit), "meta"), el("p", won(kit.price), "price"), allergy(kit), actions);
  const pic = photo(kit, true);
  pic.style.cursor = "pointer";
  pic.addEventListener("click", () => openDetail(kit));
  node.append(pic, body);
  return node;
}
function renderMenu() {
  const kits = [...kitsById.values()].filter(group[1]).sort((a, b) => (sortKey === "kit_id" ? a.kit_id - b.kit_id : a[sortKey] - b[sortKey]));
  $("menu-grid").replaceChildren(...kits.map(card));
  $("menu-status").textContent = kits.length ? "" : kitsById.size ? "이 분류에는 상품이 없어요." : "";
}
for (const g of groups) {
  const chip = button(g[0], "", () => {
    group = g;
    for (const other of $("filters").children) other.setAttribute("aria-pressed", String(other === chip));
    renderMenu();
  });
  chip.setAttribute("aria-pressed", String(g === group));
  $("filters").append(chip);
}
for (const sorter of document.querySelectorAll("[data-sort]")) {
  sorter.addEventListener("click", () => {
    sortKey = sorter.dataset.sort;
    for (const other of document.querySelectorAll("[data-sort]")) other.setAttribute("aria-pressed", String(other === sorter));
    renderMenu();
  });
}
async function loadKits() {
  $("menu-status").textContent = "메뉴를 불러오는 중이에요.";
  try {
    const kits = await api("/mealkit/kits?limit=100");
    for (const kit of kits) kitsById.set(kit.kit_id, kit);
    renderMenu();
    fillKitSelects();
    renderCartCount();
  } catch {
    $("menu-status").textContent = "메뉴를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요. (무료 서버는 첫 접속에 50초쯤 걸릴 수 있어요)";
  } finally {
    $("menu-grid").setAttribute("aria-busy", "false");
  }
}

// 4-1. 상품 자세히 보기
function openDetail(kit) {
  const grid = el("div", "", "detail-grid");
  const info = el("div", "", "detail-info");
  const tags = (kit.tags || "").split(",").map((v) => v.trim()).filter(Boolean);
  info.append(
    el("p", tags.join(" · ") || "오끼 밀키트", "eyebrow"),
    el("h2", kit.name),
    el("p", summary(kit), "meta"),
    el("p", won(kit.price), "price"),
    allergy(kit),
  );
  const actions = el("div", "", "card-actions");
  actions.append(
    button("장바구니에 담기", "cta", (event) => addToCart(kit, event.currentTarget)),
    button("조리 질문", "ghost", () => { $("detail").close(); openHelper(kit); }),
  );
  info.append(actions);
  grid.append(photo(kit, false), info);
  $("detail-body").replaceChildren(grid);
  $("detail").showModal();
}
$("detail-close").addEventListener("click", () => $("detail").close());
$("detail").addEventListener("click", (event) => { if (event.target === $("detail")) $("detail").close(); });

// ── 5. 끼니 찾기 (AI 추천) ──────────────────────────────────────
const finder = $("finder");
const choice = { people: 2, max_min: 20 };
for (const seg of finder.querySelectorAll(".seg")) {
  for (const option of seg.querySelectorAll("button")) {
    option.addEventListener("click", () => {
      choice[seg.dataset.name] = Number(option.dataset.value);
      for (const other of seg.querySelectorAll("button")) other.setAttribute("aria-pressed", String(other === option));
    });
  }
}
for (const chip of document.querySelectorAll("[data-dislike]")) {
  chip.setAttribute("aria-pressed", "false");
  chip.addEventListener("click", () => chip.setAttribute("aria-pressed", String(chip.getAttribute("aria-pressed") !== "true")));
}
const splitList = (value) => value.split(",").map((v) => v.trim()).filter(Boolean);

function pickCard(kit, reason, rank) {
  const node = el("article", "", "pick");
  const body = el("div", "", "pick-body");
  const actions = el("div", "", "card-actions");
  actions.append(
    button("담기", "cta small add", (event) => addToCart(kit, event.currentTarget)),
    button("조리 질문", "ghost small", () => openHelper(kit)),
  );
  body.append(el("span", "추천 " + rank, "pick-rank"), el("h3", kit.name), el("p", summary(kit) + " · " + won(kit.price), "meta"),
    el("p", reason, "reason"), allergy(kit), actions);
  node.append(photo(kit, false), body);
  return node;
}

finder.addEventListener("submit", async (event) => {
  event.preventDefault();
  const f = finder.elements;
  const dislikes = [...document.querySelectorAll('[data-dislike][aria-pressed="true"]')].map((c) => c.dataset.dislike)
    .concat(splitList(f.dislikes_extra.value)).slice(0, 20);
  const payload = {
    question: f.question.value.trim() || "오늘 저녁으로 뭐가 좋을까요?",
    provider: f.provider.value,
    people: Math.min(6, choice.people),
    max_min: choice.max_min,
    spicy_ok: f.spicy_ok.checked,
    likes: splitList(f.likes.value).slice(0, 20),
    dislikes,
  };
  const submit = $("finder-submit");
  const status = $("finder-status");
  submit.disabled = true;
  status.textContent = "AI가 가게 메뉴에서 고르는 중이에요…";
  $("picks").hidden = false;
  $("picks-grid").replaceChildren(el("div", "", "skeleton"), el("div", "", "skeleton"));
  $("picks-tip").textContent = "";
  $("picks").scrollIntoView({ behavior: "smooth", block: "start" });
  try {
    const result = await api("/mealkit/recommend", "POST", payload);
    const cards = result.picks.map((pick, i) => {
      const kit = kitsById.get(pick.kit_id) || { kit_id: pick.kit_id, name: "상품 " + pick.kit_id, price: 0, servings: "-", cook_min: "-", spicy: 0, tags: "", allergens: "" };
      return pickCard(kit, pick.reason, i + 1);
    });
    $("picks-grid").replaceChildren(...cards);
    if (!cards.length) $("picks-grid").append(el("p", "조건에 맞는 밀키트가 없어요. 시간이나 빼는 재료를 조금 넓혀 보세요.", "empty"));
    $("picks-tip").textContent = result.tip;
    status.textContent = "";
  } catch (error) {
    $("picks").hidden = true;
    status.textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});
$("picks-reset").addEventListener("click", () => { $("picks").hidden = true; finder.scrollIntoView({ behavior: "smooth", block: "center" }); });

// ── 6. 장바구니·주문(모의 결제) ─────────────────────────────────
const CART_KEY = "okki.cart";
let cart = [];
let cartStep = "list";
function loadCart() {
  try { cart = JSON.parse(localStorage.getItem(CART_KEY) || "[]").filter((l) => l && l.kit_id && l.qty > 0); }
  catch { cart = []; }
}
function saveCart() {
  try { localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch { /* 저장이 막혀도 계속 씁니다 */ }
  renderCartCount();
}
function renderCartCount() {
  const badge = $("cart-count");
  badge.textContent = String(cart.reduce((sum, l) => sum + l.qty, 0));
  badge.classList.remove("bump");
  void badge.offsetWidth;
  badge.classList.add("bump");
}
function addToCart(kit, trigger) {
  const line = cart.find((l) => l.kit_id === kit.kit_id);
  if (line) line.qty = Math.min(10, line.qty + 1);
  else cart.push({ kit_id: kit.kit_id, qty: 1 });
  saveCart();
  toast("🛒 " + kit.name + " 담았어요");
  if (trigger) {
    const before = trigger.textContent;
    trigger.textContent = "✓ 담았어요";
    trigger.classList.add("done");
    trigger.disabled = true;
    setTimeout(() => { trigger.textContent = before; trigger.classList.remove("done"); trigger.disabled = false; }, 1100);
  }
}
let pointsHave = 0;
let pointsUse = 0;
function totals() {
  const subtotal = cart.reduce((sum, l) => sum + (kitsById.get(l.kit_id)?.price || 0) * l.qty, 0);
  const fee = subtotal === 0 || subtotal >= rule.freeShipMin ? 0 : rule.shipFee;
  const used = cartStep === "checkout" ? Math.min(pointsUse, pointsHave, subtotal) : 0;
  return { subtotal, fee, used, total: subtotal + fee - used };
}
function setCartStep(step) {
  cartStep = step;
  $("cart-list-step").hidden = step !== "list";
  $("cart-checkout").hidden = step !== "checkout";
  $("cart-done").hidden = step !== "done";
  $("cart-back").hidden = step !== "checkout";
  $("cart-foot").hidden = step === "done";
  $("cart-next").textContent = step === "checkout" ? "💳 모의 결제하기" : "주문하기";
  $("cart-title").textContent = { list: "장바구니", checkout: "주문서", done: "주문 완료" }[step];
  $("cart-status").textContent = "";
}
function cartLine(line) {
  const kit = kitsById.get(line.kit_id);
  const row = el("div", "", "line");
  const info = el("div");
  info.append(el("strong", kit.name), el("span", won(kit.price), "meta"));
  const qty = el("div", "", "qty");
  const minus = button("−", "", () => { line.qty = Math.max(1, line.qty - 1); saveCart(); renderCart(); });
  const plus = button("+", "", () => { line.qty = Math.min(10, line.qty + 1); saveCart(); renderCart(); });
  minus.setAttribute("aria-label", kit.name + " 수량 줄이기");
  plus.setAttribute("aria-label", kit.name + " 수량 늘리기");
  qty.append(minus, el("span", String(line.qty)), plus);
  const side = el("div");
  side.append(qty, button("삭제", "remove", () => { cart = cart.filter((l) => l !== line); saveCart(); renderCart(); }));
  const pic = photo(kit, false);
  row.append(pic, info, side);
  return row;
}
function renderCart() {
  const known = cart.filter((l) => kitsById.has(l.kit_id));
  if (known.length) $("cart-items").replaceChildren(...known.map(cartLine));
  else {
    const empty = el("div", "", "empty");
    empty.append(el("b", "장바구니가 비었어요"), el("p", "마음에 드는 끼니를 담아 보세요."), button("메뉴 보러 가기", "ghost", () => { hideDrawer(); location.hash = "#menu"; }));
    $("cart-items").replaceChildren(empty);
  }
  const { subtotal, fee, used, total } = totals();
  $("cart-subtotal").textContent = won(subtotal);
  $("cart-fee").textContent = subtotal === 0 ? "0원" : fee ? won(fee) : "무료";
  for (const node of document.querySelectorAll(".totals .pt")) node.hidden = !used;
  $("cart-points").textContent = "− " + won(used);
  $("cart-total").textContent = won(total);
  const ship = $("cart-ship");
  ship.replaceChildren();
  if (subtotal > 0) {
    const left = rule.freeShipMin - subtotal;
    ship.append(el("p", left > 0 ? won(left) + " 더 담으면 무료배송이에요!" : "무료배송 조건을 채웠어요 🎉"));
    const bar = el("div", "", "ship-bar");
    const fill = el("span");
    fill.style.width = Math.min(100, Math.round((subtotal / rule.freeShipMin) * 100)) + "%";
    bar.append(fill);
    ship.append(bar);
  }
  if (cartStep === "list") $("cart-next").disabled = known.length === 0;
}
function openCart(step = "list") {
  loadCart();
  setCartStep(step);
  renderCart();
  showDrawer("cart");
}
$("open-cart").addEventListener("click", () => openCart());
$("cart-back").addEventListener("click", () => { setCartStep("list"); renderCart(); });

// 6-0. (리워드 시험판) 주문서에서 포인트 쓰기
async function loadCheckoutPoints() {
  pointsUse = 0;
  $("cart-checkout").elements.points_use.value = "0";
  try { pointsHave = (await api("/mealkit/points/me")).balance; } catch { pointsHave = 0; }
  $("points-have").textContent = "보유 " + pointsHave.toLocaleString("ko-KR") + "P";
  $("points-use").hidden = pointsHave <= 0;
  renderCart();
}
$("cart-checkout").elements.points_use.addEventListener("input", (event) => {
  pointsUse = Math.max(0, Math.min(Number(event.target.value) || 0, pointsHave));
  renderCart();
});
$("points-all").addEventListener("click", () => {
  pointsUse = Math.min(pointsHave, totals().subtotal);
  $("cart-checkout").elements.points_use.value = String(pointsUse);
  renderCart();
});
$("cart-next").addEventListener("click", async () => {
  if (cartStep === "list") {
    if (!token) {
      hideDrawer();
      openLogin("signup", "주문하려면 회원가입 또는 로그인이 필요해요. 시연용이라 1분이면 끝나요.", () => openCart("checkout"));
      return;
    }
    setCartStep("checkout");
    void loadCheckoutPoints();
    $("cart-checkout").elements.receiver.focus();
    return;
  }
  await placeOrder();
});
async function placeOrder() {
  const form = $("cart-checkout");
  if (!form.reportValidity()) return;
  const next = $("cart-next");
  next.disabled = true;
  $("cart-status").textContent = "모의 결제 중이에요…";
  try {
    const items = cart.filter((l) => kitsById.has(l.kit_id)).map((l) => ({ kit_id: l.kit_id, qty: l.qty }));
    const used = totals().used;
    const order = await api("/mealkit/orders", "POST", { items, receiver: form.elements.receiver.value.trim(), request: form.elements.request.value.trim(), points_use: used });
    pointsUse = 0;
    cart = [];
    saveCart();
    form.reset();
    const done = el("div", "", "done-box");
    done.append(
      el("p", "주문 완료!", "big"),
      el("p", "주문 번호 " + order.order_id + " · " + won(order.total) + (order.ship_fee ? " (배송비 포함)" : " (무료배송)") + (order.points_used ? " · 포인트 " + order.points_used + "P 사용" : "")),
      el("p", "실제 결제·배송은 되지 않는 시연용 주문이에요.", "muted small"),
      button("내 주문 보기", "cta", () => openOrders()),
    );
    $("cart-done").replaceChildren(done);
    setCartStep("done");
  } catch (error) {
    $("cart-status").textContent = error.message;
  } finally {
    next.disabled = false;
  }
}

// 6-1. 내 주문
let myShares = [];
function shareControl(order, item) {
  const share = myShares.find((s) => s.order_id === order.order_id && s.kit_id === item.kit_id && s.status !== "초안");
  if (share) {
    const names = { "제출": "확인 대기", "승인": "+" + share.points + "P 적립", "반려": "반려됨 · 다시 제출 가능" };
    const tag = el("span", names[share.status], "share-tag" + (share.status === "승인" ? " ok" : ""));
    if (share.status !== "반려") return tag;
  }
  if (!item.kit_id) return null;
  return button("📣 후기 공유 +" + sharePoints + "P", "share-btn", () => openShare(order, item));
}
function orderCard(order, showUser) {
  const box = el("article", "", "order");
  const when = new Date(order.created_at).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
  const head = el("div", "", "order-head");
  head.append(el("strong", "주문 " + order.order_id), el("span", order.status));
  const list = el("ul");
  for (const item of order.items || []) {
    const li = el("li", item.name + " × " + item.qty + " · " + won(item.price * item.qty));
    const control = showUser ? null : shareControl(order, item);
    if (control) li.append(control);
    list.append(li);
  }
  box.append(head, el("p", when + " · 받는 분 " + order.receiver + (order.request ? " · " + order.request : ""), "meta"), list,
    el("p", "결제 " + won(order.total) + (order.ship_fee ? " (배송비 " + won(order.ship_fee) + ")" : " (무료배송)") + (order.points_used ? " · 포인트 " + order.points_used + "P" : ""), "sum"));
  if (showUser) box.append(el("p", "회원 " + String(order.user_id).slice(0, 8), "meta"));
  return box;
}
async function openOrders() {
  showDrawer("orders");
  const status = $("orders-status");
  status.textContent = "주문을 불러오는 중이에요.";
  $("orders-list").replaceChildren();
  try {
    const [orders, points, shares] = await Promise.all([api("/mealkit/orders/me"), api("/mealkit/points/me"), api("/mealkit/shares/me")]);
    myShares = shares;
    sharePoints = points.per_share;
    const box = $("points-box");
    box.replaceChildren(el("small", "내 포인트 (시험판 · 모의)"), el("b", points.balance.toLocaleString("ko-KR") + "P"),
      el("small", "후기 공유 1건 승인마다 " + points.per_share + "P · 다음 주문 때 사용"));
    $("orders-list").replaceChildren(...orders.map((o) => orderCard(o, false)));
    status.textContent = orders.length ? "" : "아직 주문이 없어요. 마음에 드는 끼니를 담아 보세요.";
  } catch (error) {
    status.textContent = error.message;
  }
}

// ── 7. 조리 도우미 (질문·👍👎·FAQ 근거·사진 평가) ───────────────
let helperKit = null;
const quickSets = ["다음 단계는 뭐예요?", "양을 늘리고 싶어요", "보관은 어떻게 해요?", "싱거우면 어떻게 해요?"];
function fillKitSelects() {
  const options = () => [...kitsById.values()].map((k) => new Option(k.name, k.kit_id));
  $("helper-kit").replaceChildren(new Option("밀키트를 골라 주세요", ""), ...options());
  $("promo-kit").replaceChildren(...options());
  $("faq-kit").replaceChildren(new Option("모든 상품 공통", ""), ...options());
  renderFaqs();
}
function helloMessage() {
  const box = el("li", "", "chat-hello");
  box.textContent = helperKit
    ? helperKit.name + " 조리 중 궁금한 점을 물어보세요. 조리 순서와 가게 FAQ를 근거로 3문장 안에 답해요."
    : "먼저 위에서 밀키트를 골라 주세요.";
  return box;
}
function selectHelperKit(kit) {
  helperKit = kit;
  $("helper-kit").value = kit ? String(kit.kit_id) : "";
  $("chat-log").replaceChildren(helloMessage());
  $("chat-status").textContent = "";
  $("quick-questions").replaceChildren(...(kit ? quickSets : []).map((q) => button(q, "", () => askHelper(q))));
  resetPhoto();
}
$("helper-kit").addEventListener("change", () => selectHelperKit(kitsById.get(Number($("helper-kit").value)) || null));
function openHelper(kit, tab = "chat") {
  if (kit && (!helperKit || helperKit.kit_id !== kit.kit_id)) selectHelperKit(kit);
  else if (!$("chat-log").children.length) selectHelperKit(helperKit);
  showTab(tab);
  showDrawer("helper-drawer");
  if (tab === "chat" && helperKit) setTimeout(() => $("chat-form").elements.question.focus(), 60);
}
$("helper-open").addEventListener("click", () => openHelper(null));
$("photo-open").addEventListener("click", () => openHelper(null, "photo"));
function showTab(tab) {
  const chat = tab === "chat";
  $("tab-chat").setAttribute("aria-selected", String(chat));
  $("tab-photo").setAttribute("aria-selected", String(!chat));
  $("pane-chat").hidden = !chat;
  $("pane-photo").hidden = chat;
  $("chat-form").hidden = !chat;
}
$("tab-chat").addEventListener("click", () => showTab("chat"));
$("tab-photo").addEventListener("click", () => showTab("photo"));

function aiBubble(result) {
  const li = el("li", "", "bubble ai");
  const at = result.answer.lastIndexOf("※");
  li.append(document.createTextNode(at > 0 ? result.answer.slice(0, at).trim() : result.answer));
  if (at > 0) li.append(el("span", result.answer.slice(at).trim(), "note"));
  for (const source of result.sources || []) li.append(el("span", "📎 가게 FAQ · " + source, "src"));
  if (result.chat_id) {
    const rate = el("div", "", "rate");
    const up = button("👍 도움돼요", "");
    const down = button("👎 아쉬워요", "");
    const note = el("small", "");
    const send = async (helpful, chosen) => {
      try {
        await api("/mealkit/chats/" + result.chat_id + "/feedback", "POST", { helpful });
        up.setAttribute("aria-pressed", String(chosen === up));
        down.setAttribute("aria-pressed", String(chosen === down));
        note.textContent = helpful ? "고마워요! 다음 답변에 참고할게요." : "알려 주셔서 고마워요.";
      } catch (error) { note.textContent = error.message; }
    };
    up.addEventListener("click", () => send(true, up));
    down.addEventListener("click", () => send(false, down));
    rate.append(up, down, note);
    li.append(rate);
  }
  return li;
}
async function askHelper(question) {
  if (!helperKit) { $("chat-status").textContent = "먼저 밀키트를 골라 주세요."; $("helper-kit").focus(); return; }
  const kit = helperKit;
  const log = $("chat-log");
  log.append(el("li", question, "bubble me"));
  const typing = el("li", "답변을 만드는 중이에요…", "bubble ai typing");
  log.append(typing);
  typing.scrollIntoView({ block: "end" });
  $("chat-send").disabled = true;
  $("chat-status").textContent = "";
  try {
    const result = await api("/mealkit/cook", "POST", { kit_id: kit.kit_id, question, provider: finder.elements.provider.value });
    if (kit !== helperKit) return;
    typing.replaceWith(aiBubble(result));
  } catch (error) {
    typing.remove();
    if (kit === helperKit) $("chat-status").textContent = error.message;
  } finally {
    $("chat-send").disabled = false;
    log.lastElementChild?.scrollIntoView({ block: "end" });
  }
}
$("chat-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const input = $("chat-form").elements.question;
  const question = input.value.trim();
  if (!question) return;
  input.value = "";
  void askHelper(question);
});

// 7-1. 사진 평가: 브라우저에서 크기를 줄여(위치 정보 같은 사진 속 정보도 빠짐) 보냅니다. 서버는 저장하지 않습니다.
let photoData = "";
function resetPhoto() {
  photoData = "";
  $("photo-file").value = "";
  $("photo-preview").hidden = true;
  $("photo-drop-text").hidden = false;
  $("photo-send").disabled = true;
  $("photo-status").textContent = "";
  $("photo-result").hidden = true;
}
function shrinkImage(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      const scale = Math.min(1, 1280 / Math.max(image.width, image.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(image.width * scale);
      canvas.height = Math.round(image.height * scale);
      canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL("image/jpeg", 0.85));
    };
    image.onerror = () => { URL.revokeObjectURL(url); reject(new Error("사진을 열 수 없어요.")); };
    image.src = url;
  });
}
$("photo-file").addEventListener("change", async () => {
  const file = $("photo-file").files[0];
  if (!file) return;
  if (!/^image\/(jpeg|png|webp)$/.test(file.type)) { $("photo-status").textContent = "JPG·PNG·WEBP 사진만 올릴 수 있어요."; return; }
  try {
    photoData = await shrinkImage(file);
    if (photoData.length > 2_800_000) throw new Error("사진이 너무 커요. 다른 사진을 골라 주세요.");
    $("photo-preview").src = photoData;
    $("photo-preview").hidden = false;
    $("photo-drop-text").hidden = true;
    $("photo-send").disabled = false;
    $("photo-status").textContent = "";
  } catch (error) {
    photoData = "";
    $("photo-status").textContent = error.message;
  }
});
$("photo-send").addEventListener("click", async () => {
  if (!helperKit) { $("photo-status").textContent = "먼저 위에서 어떤 밀키트인지 골라 주세요."; $("helper-kit").focus(); return; }
  if (!photoData) return;
  $("photo-send").disabled = true;
  $("photo-status").textContent = "사진을 살펴보는 중이에요…";
  try {
    const result = await api("/mealkit/photo-check", "POST", { kit_id: helperKit.kit_id, image: photoData });
    $("photo-result").textContent = result.comment;
    $("photo-result").hidden = false;
    $("photo-status").textContent = "";
  } catch (error) {
    $("photo-status").textContent = error.message;
  } finally {
    $("photo-send").disabled = false;
  }
});

// ── 7-2. 후기 공유하고 포인트 받기 (리워드 시험판) ─────────────────
let sharePoints = 500;
let shareTarget = null;
let shareDraftId = null;
const shareForm = $("share-form");
function openShare(order, item) {
  shareTarget = { order, item };
  shareDraftId = null;
  shareForm.reset();
  $("share-kit").textContent = "주문 " + order.order_id + " · " + item.name;
  $("share-points").textContent = sharePoints + "P";
  $("share-step2").hidden = true;
  $("share-submit").disabled = true;
  $("share-status").textContent = "";
  $("share-issues").textContent = "";
  $("share").showModal();
}
$("share-close").addEventListener("click", () => $("share").close());
$("share-draft").addEventListener("click", async () => {
  const f = shareForm.elements;
  if (f.comment.value.trim().length < 10) { $("share-status").textContent = "소감을 10자 이상 직접 써 주세요."; f.comment.focus(); return; }
  $("share-draft").disabled = true;
  $("share-status").textContent = "AI가 내 소감을 다듬는 중이에요…";
  try {
    const draft = await api("/mealkit/shares/draft", "POST", {
      order_id: shareTarget.order.order_id, kit_id: shareTarget.item.kit_id, channel: f.channel.value,
      comment: f.comment.value.trim(), provider: finder.elements.provider.value,
    });
    shareDraftId = draft.id;
    f.body.value = draft.body;
    $("share-issues").textContent = draft.issues.length ? "⚠ 고쳐야 할 점: " + draft.issues.join(" / ") : "✅ 검수 통과 · 글을 복사해 내 SNS에 올린 뒤 주소를 넣어 주세요.";
    $("share-step2").hidden = false;
    $("share-submit").disabled = false;
    $("share-status").textContent = "";
  } catch (error) {
    $("share-status").textContent = error.message;
  } finally {
    $("share-draft").disabled = false;
  }
});
$("share-copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(shareForm.elements.body.value); toast("글을 복사했어요."); } catch { toast("직접 선택해 복사해 주세요."); }
});
shareForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const f = shareForm.elements;
  if (!shareDraftId) return;
  if (!f.url.value.trim()) { $("share-status").textContent = "게시물 주소를 넣어 주세요."; f.url.focus(); return; }
  $("share-submit").disabled = true;
  $("share-status").textContent = "제출하는 중이에요…";
  try {
    await api("/mealkit/shares/" + shareDraftId + "/submit", "POST", { body: f.body.value, url: f.url.value.trim() });
    $("share").close();
    toast("제출했어요! 관리자 확인 후 " + sharePoints + "P가 쌓여요.");
    void openOrders();
  } catch (error) {
    $("share-status").textContent = error.message;
    $("share-submit").disabled = false;
  }
});

// ── 8. 자주 묻는 질문 ──────────────────────────────────────────
let faqs = [];
function renderFaqs() {
  $("faq-list").replaceChildren(...faqs.map((faq) => {
    const item = el("details");
    const head = el("summary");
    const title = el("span");
    const kit = faq.kit_id ? kitsById.get(faq.kit_id) : null;
    if (kit) title.append(el("span", kit.name, "faq-kit"));
    title.append(document.createTextNode(faq.question));
    head.append(title);
    item.append(head, el("p", faq.answer));
    return item;
  }));
  renderAdminFaqs();
}
async function loadFaqs() {
  try { faqs = await api("/mealkit/faqs"); } catch { faqs = []; }
  renderFaqs();
}

// ── 9. 매장 지도 (카카오맵, 실패하면 링크 안내) ─────────────────
const STORE = { lat: 36.6575, lng: 126.6735, name: "오끼 (시연용 가상 매장)" };
let mapStarted = false;
function mapFallback(message) {
  const box = $("map");
  box.classList.add("fallback");
  box.replaceChildren(el("p", "📍 " + STORE.name), el("p", message, "muted"));
}
function loadMap() {
  if (mapStarted) return;
  mapStarted = true;
  if (!rule.kakaoKey) { mapFallback("지도는 '카카오맵에서 보기'로 확인할 수 있어요."); return; }
  const script = document.createElement("script");
  script.src = "https://dapi.kakao.com/v2/maps/sdk.js?autoload=false&appkey=" + encodeURIComponent(rule.kakaoKey);
  script.onerror = () => mapFallback("지도를 불러오지 못했어요. '카카오맵에서 보기'를 눌러 주세요.");
  script.onload = () => {
    try {
      window.kakao.maps.load(() => {
        const center = new window.kakao.maps.LatLng(STORE.lat, STORE.lng);
        const map = new window.kakao.maps.Map($("map"), { center, level: 4 });
        new window.kakao.maps.Marker({ map, position: center, title: STORE.name });
      });
    } catch { mapFallback("지도를 불러오지 못했어요. '카카오맵에서 보기'를 눌러 주세요."); }
  };
  document.head.append(script);
}
// 9-1. 지도 구역이 화면에 가까워지면 불러옵니다 (첫 화면을 가볍게)
new IntersectionObserver((entries, observer) => {
  if (entries.some((e) => e.isIntersecting)) { observer.disconnect(); configReady.then(loadMap); }
}, { rootMargin: "300px" }).observe($("map"));

// ── 10. 관리 창 (관리자만) ─────────────────────────────────────
const adminDialog = $("admin");
let adminTab = "dash";
function showAdminTab(tab) {
  adminTab = tab;
  for (const b of document.querySelectorAll("[data-admin-tab]")) b.setAttribute("aria-selected", String(b.dataset.adminTab === tab));
  for (const pane of document.querySelectorAll("[data-admin-pane]")) pane.hidden = pane.dataset.adminPane !== tab;
  if (tab === "dash") void loadStats();
  if (tab === "promo") void loadPromoHistory();
  if (tab === "orders") void loadAdminOrders();
  if (tab === "shares") void loadAdminShares();
}
for (const b of document.querySelectorAll("[data-admin-tab]")) b.addEventListener("click", () => showAdminTab(b.dataset.adminTab));
$("open-admin").addEventListener("click", () => { adminDialog.showModal(); showAdminTab(adminTab); });
$("admin-close").addEventListener("click", () => adminDialog.close());

// 10-1. 대시보드
function bars(rows, herb) {
  const max = Math.max(1, ...rows.map((r) => r[1]));
  return rows.map(([label, value]) => {
    const row = el("div", "", "bar-row");
    const track = el("div", "", "bar-track");
    const fill = el("span", "", herb ? "herb" : "");
    fill.style.width = Math.max(3, (value / max) * 100) + "%";
    track.append(fill);
    row.append(el("span", label), track, el("b", String(value)));
    return row;
  });
}
async function loadStats() {
  $("dash-status").textContent = "숫자를 불러오는 중이에요.";
  try {
    const s = await api("/mealkit/admin/stats");
    const feedbackTotal = s.feedback.up + s.feedback.down;
    const kpi = (label, value, note) => { const box = el("div", "", "kpi"); box.append(el("span", label), el("b", value), el("small", note || "")); return box; };
    $("kpis").replaceChildren(
      kpi("주문", s.orders + "건", "모의 결제"),
      kpi("모의 매출", won(s.revenue), "평균 " + won(s.avg_order)),
      kpi("👍 비율", feedbackTotal ? Math.round((s.feedback.up / feedbackTotal) * 100) + "%" : "-", "평가 " + feedbackTotal + "건"),
      kpi("홍보 문구 검수 통과", s.promos.total ? s.promos.passed + "/" + s.promos.total : "-", "자동 검수"),
    );
    $("top-kits").replaceChildren(...(s.top_kits.length ? bars(s.top_kits.map((k) => [k.name, k.qty])) : [el("p", "아직 주문이 없어요.", "muted")]));
    $("ai-usage").replaceChildren(...bars([["추천", s.chats["추천"]], ["조리 질문", s.chats["조리"]], ["👍", s.feedback.up], ["👎", s.feedback.down], ["최근 24시간 AI 호출", s.ai_calls_24h]], true));
    $("dash-status").textContent = "AI 호출 수는 서버를 다시 켜면 0부터 셉니다.";
  } catch (error) {
    $("dash-status").textContent = error.message;
  }
}

// 10-2. 홍보 문구 (채널·말투, 자동 검수, ⭐, 이력)
const channelNames = { instagram: "인스타그램", daangn: "당근", blog: "블로그" };
function copyCard(copy) {
  const box = el("article", "", "copy" + (copy.passed ? "" : " fail"));
  const head = el("div", "", "copy-head");
  head.append(el("span", channelNames[copy.channel] || copy.channel, "chan"), el("span", copy.tone, "meta"),
    el("span", copy.passed ? "검수 통과" : "검수 실패", "flag " + (copy.passed ? "ok" : "bad")));
  const actions = el("div", "", "copy-actions");
  const star = button(copy.favorite ? "⭐" : "☆", "icon-btn", async () => {
    try {
      const saved = await api("/mealkit/promos/" + copy.id, "PATCH", { favorite: !copy.favorite });
      copy.favorite = saved.favorite;
      star.textContent = copy.favorite ? "⭐" : "☆";
      star.setAttribute("aria-pressed", String(copy.favorite));
      toast(copy.favorite ? "즐겨찾기했어요. 다음 문구의 예시로 쓰여요." : "즐겨찾기를 뺐어요.");
    } catch (error) { toast(error.message); }
  });
  star.setAttribute("aria-label", "즐겨찾기");
  star.setAttribute("aria-pressed", String(Boolean(copy.favorite)));
  star.disabled = !copy.passed;
  const copyBtn = button("복사", "icon-btn", async () => {
    try { await navigator.clipboard.writeText(copy.body); toast("복사했어요."); } catch { toast("자동 복사가 안 돼요. 직접 선택해 복사해 주세요."); }
  });
  actions.append(star, copyBtn);
  head.append(actions);
  box.append(head);
  if (copy.kit?.name) box.append(el("span", copy.kit.name, "meta"));
  if (copy.issues) box.append(el("p", "⚠ " + copy.issues, "small"));
  box.append(el("p", copy.body, "copy-text"));
  return box;
}
$("promo-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = $("promo-form");
  const channels = [...form.querySelectorAll('[name="channels"]:checked')].map((c) => c.value);
  if (!channels.length) { $("promo-status").textContent = "채널을 하나 이상 골라 주세요."; return; }
  $("promo-submit").disabled = true;
  $("promo-status").textContent = "AI가 문구를 쓰고 서버가 검수하는 중이에요…";
  $("promo-result").replaceChildren();
  try {
    const result = await api("/mealkit/promo/v2", "POST", {
      kit_id: Number(form.elements.kit_id.value), channels, tone: form.querySelector('[name="tone"]:checked').value,
      provider: finder.elements.provider.value,
    });
    $("promo-result").replaceChildren(...result.copies.map(copyCard));
    $("promo-status").textContent = result.examples_used.length
      ? "⭐ 예시를 참고했어요: " + result.examples_used.map((c) => channelNames[c]).join(", ") : "";
    void loadPromoHistory();
  } catch (error) {
    $("promo-status").textContent = error.message;
  } finally {
    $("promo-submit").disabled = false;
  }
});
async function loadPromoHistory() {
  try {
    const rows = await api("/mealkit/promos");
    $("promo-history").replaceChildren(...(rows.length ? rows.slice(0, 12).map(copyCard) : [el("p", "아직 만든 문구가 없어요.", "muted")]));
  } catch (error) {
    $("promo-history").replaceChildren(el("p", error.message, "muted"));
  }
}

// 10-3. 전체 주문
async function loadAdminOrders() {
  $("admin-orders-status").textContent = "불러오는 중이에요.";
  try {
    const orders = await api("/mealkit/admin/orders");
    $("admin-orders").replaceChildren(...orders.map((o) => orderCard(o, true)));
    $("admin-orders-status").textContent = orders.length ? "" : "아직 주문이 없어요.";
  } catch (error) {
    $("admin-orders-status").textContent = error.message;
  }
}

// 10-3-1. 후기 공유 확인 (리워드 시험판)
let shareFilter = "제출";
for (const chip of document.querySelectorAll("#share-filter [data-status]")) {
  chip.addEventListener("click", () => {
    shareFilter = chip.dataset.status;
    for (const other of document.querySelectorAll("#share-filter [data-status]")) other.setAttribute("aria-pressed", String(other === chip));
    void loadAdminShares();
  });
}
function adminShareCard(share) {
  const box = el("article", "", "copy share-card");
  const head = el("div", "", "copy-head");
  head.append(el("span", channelNames[share.channel] || share.channel, "chan"), el("span", (share.kit?.name || "") + " · 주문 " + share.order_id, "meta"),
    el("span", share.status, "flag " + (share.status === "반려" ? "bad" : "ok")));
  box.append(head);
  if (share.url) {
    const link = el("a", share.url);
    link.href = share.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    box.append(link);
  }
  box.append(el("p", "손님 소감: " + share.comment, "meta"), el("p", share.body, "copy-text"));
  if (share.status === "제출") {
    const check = el("label", "", "check");
    const input = el("input");
    input.type = "checkbox";
    check.append(input, document.createTextNode(" 게시물 첫 부분의 #광고 표시를 직접 확인했어요"));
    const send = async (approve) => {
      try {
        await api("/mealkit/admin/shares/" + share.id + "/review", "POST", { approve, disclosure_checked: input.checked });
        toast(approve ? "승인했어요. " + sharePoints + "P를 적립했어요." : "반려했어요.");
        void loadAdminShares();
      } catch (error) { toast(error.message); }
    };
    const actions = el("div", "", "copy-actions");
    actions.append(button("승인 +" + sharePoints + "P", "icon-btn", () => send(true)), button("반려", "icon-btn", () => send(false)));
    box.append(check, actions);
  }
  return box;
}
async function loadAdminShares() {
  $("admin-shares-status").textContent = "불러오는 중이에요.";
  try {
    const rows = await api("/mealkit/admin/shares?status=" + encodeURIComponent(shareFilter));
    $("admin-shares").replaceChildren(...rows.map(adminShareCard));
    $("admin-shares-status").textContent = rows.length ? "" : "해당하는 후기가 없어요.";
  } catch (error) {
    $("admin-shares-status").textContent = error.message;
  }
}

// 10-4. FAQ 관리
function renderAdminFaqs() {
  $("admin-faqs").replaceChildren(...faqs.map((faq) => {
    const row = el("div", "", "admin-faq");
    const text = el("div");
    const kit = faq.kit_id ? kitsById.get(faq.kit_id) : null;
    text.append(el("b", (kit ? "[" + kit.name + "] " : "[공통] ") + faq.question), el("p", faq.answer, "meta"), el("p", "키워드: " + (faq.keywords || "-"), "allergy"));
    row.append(text, button("삭제", "icon-btn", async () => {
      try { await api("/mealkit/faqs/" + faq.id, "DELETE"); await loadFaqs(); toast("삭제했어요."); } catch (error) { toast(error.message); }
    }));
    return row;
  }));
}
$("faq-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = $("faq-form");
  if (!form.reportValidity()) return;
  const data = Object.fromEntries(new FormData(form));
  try {
    await api("/mealkit/faqs", "POST", { ...data, kit_id: data.kit_id ? Number(data.kit_id) : null });
    form.reset();
    $("faq-status").textContent = "추가했어요. 조리 도우미가 바로 참고해요.";
    await loadFaqs();
  } catch (error) {
    $("faq-status").textContent = error.message;
  }
});

// ── 11. 상단 바: 스크롤하면 선을 긋고, 지금 보는 구역을 표시 ─────
const sections = ["finder", "menu", "helper", "faq", "store"].map((id) => $(id));
window.addEventListener("scroll", () => {
  document.querySelector(".topbar").classList.toggle("scrolled", window.scrollY > 10);
  let current = "finder";
  for (const section of sections) if (section.getBoundingClientRect().top < 140) current = section.id;
  for (const link of document.querySelectorAll(".topnav a")) link.classList.toggle("active", link.getAttribute("href") === "#" + current);
}, { passive: true });

// ── 12. 처음 준비 ─────────────────────────────────────────────
const configReady = api("/mealkit/config").then((config) => {
  rule.freeShipMin = config.free_ship_min;
  rule.shipFee = config.ship_fee;
  rule.kakaoKey = config.kakao_js_key || "";
}).catch(() => {});
loadCart();
updateAccount();
void loadKits().then(loadFaqs);
