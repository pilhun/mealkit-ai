"use strict";

// 오끼 장바구니·주문(모의 결제)·내 주문·회사 소개 지도·입력 편의 기능
// mealkit.js가 만든 window.okki 도구(api, textElement 등)를 함께 씁니다.
const ok = window.okki;
const $ = (id) => document.getElementById(id);
const won = (value) => ok.priceFormat.format(value) + "원";

// 1. 배송비 규칙을 담기 위한 변수 (서버 /mealkit/config 값으로 다시 맞춥니다)
const rule = { freeShipMin: 30000, shipFee: 3000, kakaoKey: "" };
const CART_KEY = "okki.cart";

// 2. 장바구니를 이 브라우저에 저장하고 읽기 위한 코드 (저장이 막힌 환경에서도 화면은 동작)
let cart = [];
function loadCart() {
  try { cart = JSON.parse(localStorage.getItem(CART_KEY) || "[]").filter((line) => line && line.kit_id && line.qty > 0); }
  catch { cart = []; }
}
function saveCart() {
  try { localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch { /* 저장이 막혀도 이번 화면에서는 계속 씁니다 */ }
  renderCartCount();
}
function renderCartCount() {
  $("cart-count").textContent = String(cart.reduce((sum, line) => sum + line.qty, 0));
}

// 3. 상품을 담기 위한 코드 (같은 상품은 수량만 늘림, 최대 10개)
ok.addToCart = (kit, button) => {
  const line = cart.find((item) => item.kit_id === kit.kit_id);
  if (line) line.qty = Math.min(10, line.qty + 1);
  else cart.push({ kit_id: kit.kit_id, qty: 1 });
  saveCart();
  if (button) {
    const before = button.textContent;
    button.textContent = "✓ 담았어요";
    button.disabled = true;
    setTimeout(() => { button.textContent = before; button.disabled = false; }, 1200);
  }
};

// 4. 합계·배송비를 계산하기 위한 코드 (화면 안내용, 실제 금액은 서버가 다시 계산)
function cartTotals() {
  const subtotal = cart.reduce((sum, line) => sum + (ok.kitsById.get(line.kit_id)?.price || 0) * line.qty, 0);
  const fee = subtotal === 0 || subtotal >= rule.freeShipMin ? 0 : rule.shipFee;
  return { subtotal, fee, total: subtotal + fee };
}

// 5. 장바구니 창을 그리기 위한 코드
const cartDialog = $("mk-cart");
let cartStep = "list";
function setStep(step) {
  cartStep = step;
  $("cart-step-list").hidden = step !== "list";
  $("cart-step-checkout").hidden = step !== "checkout";
  $("cart-step-done").hidden = step !== "done";
  $("cart-back").hidden = step !== "checkout";
  $("cart-next").hidden = step === "done" || (step === "list" && cart.length === 0);
  $("cart-next").textContent = step === "checkout" ? "모의 결제하기" : "주문하기";
  $("mk-cart-title").textContent = { list: "장바구니", checkout: "주문서", done: "주문 완료" }[step];
  $("cart-status").textContent = "";
}

function cartLine(line) {
  const kit = ok.kitsById.get(line.kit_id);
  const row = ok.textElement("div", "", "cart-line");
  if (!kit) return row;
  const minus = ok.textElement("button", "−", "secondary qty-button");
  const plus = ok.textElement("button", "+", "secondary qty-button");
  const remove = ok.textElement("button", "삭제", "link-button");
  minus.type = plus.type = remove.type = "button";
  minus.setAttribute("aria-label", kit.name + " 수량 줄이기");
  plus.setAttribute("aria-label", kit.name + " 수량 늘리기");
  minus.addEventListener("click", () => { line.qty = Math.max(1, line.qty - 1); saveCart(); renderCart(); });
  plus.addEventListener("click", () => { line.qty = Math.min(10, line.qty + 1); saveCart(); renderCart(); });
  remove.addEventListener("click", () => { cart = cart.filter((item) => item !== line); saveCart(); renderCart(); });
  const qty = ok.textElement("span", String(line.qty), "qty-value");
  const info = ok.textElement("div", "", "cart-info");
  info.append(ok.textElement("strong", kit.name), ok.textElement("span", won(kit.price) + " × " + line.qty, "kit-line"));
  const controls = ok.textElement("div", "", "qty-controls");
  controls.append(minus, qty, plus, remove);
  row.append(ok.kitPhoto(kit), info, controls);
  return row;
}

function renderCart() {
  const known = cart.filter((line) => ok.kitsById.has(line.kit_id));
  $("cart-items").replaceChildren(...(known.length ? known.map(cartLine) : [ok.textElement("p", "장바구니가 비어 있어요. 마음에 드는 끼니를 담아 보세요.", "muted")]));
  const { subtotal, fee, total } = cartTotals();
  $("cart-subtotal").textContent = won(subtotal);
  $("cart-fee").textContent = fee ? won(fee) : "무료";
  $("cart-total").textContent = won(total);
  // 5-1. 무료배송까지 남은 금액을 보여 줘 한 개 더 담도록 돕는 안내 (수익화 장치)
  const ship = $("cart-ship");
  ship.replaceChildren();
  if (subtotal > 0) {
    const left = rule.freeShipMin - subtotal;
    ship.append(ok.textElement("p", left > 0 ? won(left) + " 더 담으면 무료배송이에요!" : "무료배송 조건을 채웠어요 🎉"));
    const bar = ok.textElement("div", "", "ship-bar");
    const fill = ok.textElement("span", "");
    fill.style.width = Math.min(100, Math.round((subtotal / rule.freeShipMin) * 100)) + "%";
    bar.append(fill);
    ship.append(bar);
  }
  if (cartStep === "list") $("cart-next").hidden = known.length === 0;
}

function openCart() {
  loadCart();
  setStep("list");
  renderCart();
  cartDialog.showModal();
}
$("mk-cart-open").addEventListener("click", openCart);
$("cart-close").addEventListener("click", () => cartDialog.close());
$("cart-back").addEventListener("click", () => { setStep("list"); renderCart(); });

// 6. 주문하기 → (로그인 확인) → 주문서 → 모의 결제
let resumeCheckout = false;
$("cart-next").addEventListener("click", async () => {
  if (cartStep === "list") {
    if (!ok.token()) {
      resumeCheckout = true;
      cartDialog.close();
      ok.openLogin("signup", "주문하려면 회원가입 또는 로그인이 필요해요. 시연용이라 1분이면 끝나요.");
      return;
    }
    setStep("checkout");
    $("cart-step-checkout").elements.receiver.focus();
    return;
  }
  if (cartStep === "checkout") await placeOrder();
});
document.addEventListener("okki:login", () => {
  if (!resumeCheckout) return;
  resumeCheckout = false;
  loadCart();
  setStep("checkout");
  renderCart();
  cartDialog.showModal();
});

async function placeOrder() {
  const form = $("cart-step-checkout");
  if (!form.reportValidity()) return;
  const next = $("cart-next");
  next.disabled = true;
  $("cart-status").textContent = "모의 결제 중입니다…";
  try {
    const items = cart.filter((line) => ok.kitsById.has(line.kit_id)).map((line) => ({ kit_id: line.kit_id, qty: line.qty }));
    const order = await ok.api("/mealkit/orders", "POST", {
      items, receiver: form.elements.receiver.value.trim(), request: form.elements.request.value.trim(),
    });
    cart = [];
    saveCart();
    form.reset();
    const done = $("cart-step-done");
    done.replaceChildren(
      ok.textElement("p", "🎉 주문이 완료됐어요 (모의 결제)", "done-title"),
      ok.textElement("p", "주문 번호 " + order.order_id + " · 결제 금액 " + won(order.total) + (order.ship_fee ? " (배송비 포함)" : " (무료배송)")),
      ok.textElement("p", "실제 결제·배송은 되지 않는 시연용 주문입니다.", "mk-notice"),
    );
    const go = ok.textElement("button", "내 주문 보기", "button");
    go.type = "button";
    go.addEventListener("click", () => { cartDialog.close(); location.hash = "#orders"; loadOrders(); });
    done.append(go);
    setStep("done");
  } catch (error) {
    $("cart-status").textContent = error.message;
  } finally {
    next.disabled = false;
  }
}

// 7. 내 주문·전체 주문(관리자)을 그리기 위한 코드
function orderCard(order, showUser) {
  const card = ok.textElement("article", "", "order-card");
  const when = new Date(order.created_at).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
  const head = ok.textElement("div", "", "order-head");
  head.append(ok.textElement("strong", "주문 " + order.order_id), ok.textElement("span", order.status, "order-status"));
  const list = ok.textElement("ul", "", "order-items");
  for (const item of order.items || []) list.append(ok.textElement("li", item.name + " × " + item.qty + " · " + won(item.price * item.qty)));
  card.append(
    head,
    ok.textElement("p", when + " · 받는 분 " + order.receiver + (order.request ? " · " + order.request : ""), "kit-line"),
    list,
    ok.textElement("p", "결제 " + won(order.total) + (order.ship_fee ? " (배송비 " + won(order.ship_fee) + ")" : " (무료배송)"), "order-total"),
  );
  if (showUser) card.append(ok.textElement("p", "회원 " + String(order.user_id).slice(0, 8), "mk-small muted"));
  return card;
}

async function fillOrders(path, listId, statusId, showUser) {
  const status = $(statusId);
  status.textContent = "주문을 불러오는 중입니다.";
  try {
    const orders = await ok.api(path);
    $(listId).replaceChildren(...orders.map((order) => orderCard(order, showUser)));
    status.textContent = orders.length ? "" : "아직 주문이 없어요. 마음에 드는 끼니를 담아 주문해 보세요.";
  } catch (error) {
    status.textContent = error.message;
  }
}

async function loadOrders() {
  if (!ok.token()) {
    $("orders-list").replaceChildren();
    $("orders-status").textContent = "로그인하면 내 주문을 볼 수 있어요.";
    return;
  }
  await fillOrders("/mealkit/orders/me", "orders-list", "orders-status", false);
  if (document.body.classList.contains("is-admin")) await fillOrders("/mealkit/admin/orders", "admin-orders-list", "admin-orders-status", true);
}

// 8. 회사 소개 지도: 카카오 키가 있으면 지도를, 없거나 실패하면 지도 링크 안내 카드를 보여 줍니다.
const STORE = { lat: 36.6575, lng: 126.6735, name: "오끼 (시연용 가상 매장)" };
let mapReady = false;
function mapFallback(message) {
  const box = $("mk-map");
  box.classList.add("map-fallback");
  box.replaceChildren(
    ok.textElement("p", "📍 " + STORE.name),
    ok.textElement("p", message, "muted"),
  );
}
function loadMap() {
  if (mapReady) return;
  mapReady = true;
  if (!rule.kakaoKey) { mapFallback("지도는 '카카오맵에서 보기' 버튼으로 확인할 수 있어요."); return; }
  const script = document.createElement("script");
  script.src = "https://dapi.kakao.com/v2/maps/sdk.js?autoload=false&appkey=" + encodeURIComponent(rule.kakaoKey);
  script.onerror = () => mapFallback("지도를 불러오지 못했어요. '카카오맵에서 보기'를 눌러 주세요.");
  script.onload = () => {
    try {
      window.kakao.maps.load(() => {
        const center = new window.kakao.maps.LatLng(STORE.lat, STORE.lng);
        const map = new window.kakao.maps.Map($("mk-map"), { center, level: 4 });
        new window.kakao.maps.Marker({ map, position: center, title: STORE.name });
      });
    } catch { mapFallback("지도를 불러오지 못했어요. '카카오맵에서 보기'를 눌러 주세요."); }
  };
  document.head.append(script);
}

// 9. 추천 입력 편의: 조리 시간 버튼, 자주 빼는 재료 버튼
const form = document.getElementById("recommend-form");
for (const chip of form.querySelectorAll("[data-min]")) {
  chip.addEventListener("click", () => {
    form.elements.max_min.value = chip.dataset.min;
    for (const other of form.querySelectorAll("[data-min]")) other.setAttribute("aria-pressed", String(other === chip));
  });
}
form.elements.max_min.addEventListener("input", () => {
  for (const chip of form.querySelectorAll("[data-min]")) chip.setAttribute("aria-pressed", String(chip.dataset.min === form.elements.max_min.value));
});
function dislikeList() { return form.elements.dislikes.value.split(",").map((v) => v.trim()).filter(Boolean); }
function syncDislikeChips() {
  const list = dislikeList();
  for (const chip of form.querySelectorAll("[data-dislike]")) chip.setAttribute("aria-pressed", String(list.includes(chip.dataset.dislike)));
}
for (const chip of form.querySelectorAll("[data-dislike]")) {
  chip.setAttribute("aria-pressed", "false");
  chip.addEventListener("click", () => {
    const list = dislikeList();
    const name = chip.dataset.dislike;
    form.elements.dislikes.value = (list.includes(name) ? list.filter((v) => v !== name) : [...list, name]).join(", ");
    syncDislikeChips();
  });
}
form.elements.dislikes.addEventListener("input", syncDislikeChips);

// 10. 화면이 바뀌거나 로그인 상태가 바뀔 때 다시 그리기
function onView(view) {
  if (view === "orders") void loadOrders();
  if (view === "about") loadMap();
}
document.addEventListener("okki:view", (event) => onView(event.detail));
document.addEventListener("okki:account", () => { if (location.hash === "#orders") void loadOrders(); });

// 11. 처음 준비: 장바구니 개수, 서버 설정(배송비·지도 키), 지금 화면
loadCart();
renderCartCount();
ok.api("/mealkit/config").then((config) => {
  rule.freeShipMin = config.free_ship_min;
  rule.shipFee = config.ship_fee;
  rule.kakaoKey = config.kakao_js_key || "";
}).catch(() => {}).finally(() => onView(location.hash.slice(1)));
