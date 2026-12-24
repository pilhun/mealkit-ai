"use strict";

// 1. 화면 요소를 찾기 위한 변수
const byId = (id) => document.getElementById(id);
const kitList = byId("kit-list");
const statusLine = byId("kit-status");
const moreButton = byId("kit-more");
const retryButton = byId("kit-retry");
const pageSize = 50;
const priceFormat = new Intl.NumberFormat("ko-KR");
let offset = 0;

// 2. 상품 이름을 id로 찾기 위한 변수 (추천 카드에 이름을 보여 줄 때 사용)
const kitsById = new Map();

// 3. 로그인 상태를 기억하기 위한 변수 (기존 화면과 같은 저장 위치를 써서 로그인이 이어집니다)
let accessToken = sessionStorage.getItem("aichat.accessToken");
let selectedKit = null;

// 4. 글자를 HTML로 해석하지 않고 텍스트로 넣기 위한 코드
function textElement(tag, value, className) {
  const node = document.createElement(tag);
  node.textContent = value;
  if (className) node.className = className;
  return node;
}

// 4-1. 답변 끝의 알레르기 안내를 작은 글씨로 나눠 보여 주기 위한 코드 (문구는 서버가 보낸 그대로)
function answerParts(text) {
  const at = text.lastIndexOf("※ 알레르기");
  if (at < 0) return [textElement("p", text)];
  const body = text.slice(0, at).trim();
  const notice = textElement("p", text.slice(at).trim(), "mk-notice");
  return body ? [textElement("p", body), notice] : [notice];
}

// 5. 서버에 요청하고 오류 문장을 꺼내기 위한 코드
async function api(path, method = "GET", payload) {
  const options = { method, headers: {} };
  if (payload !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(payload);
  }
  // 로그인 정보가 필요한 조회(내 주문 등)도 있어 GET에도 토큰을 함께 보냅니다.
  if (accessToken) options.headers.Authorization = "Bearer " + accessToken;
  const response = await fetch(path, options);
  let data = null;
  try { data = await response.json(); } catch { data = null; }
  if (response.status === 401 && path !== "/auth/login") {
    logout();
    throw new Error("로그인이 필요합니다. 오른쪽 위 로그인을 눌러 주세요.");
  }
  if (!response.ok) {
    const detail = data && data.detail;
    throw new Error(typeof detail === "string" ? detail : "요청을 처리하지 못했습니다. (" + response.status + ")");
  }
  return data;
}

// 6. 로그인·로그아웃 화면 상태를 바꾸기 위한 코드
const accountButton = byId("mk-account");
const loginDialog = byId("mk-login");
const loginForm = byId("mk-login-form");

function updateAccount() {
  // 로그인하면 버튼이 "내 주문"으로 바뀝니다. 관리자에게만 홍보 문구·전체 주문을 보여 줍니다. (실제 권한 검사는 서버가 합니다)
  accountButton.textContent = accessToken ? "내 주문" : "로그인";
  document.body.classList.toggle("is-member", Boolean(accessToken));
  document.body.classList.toggle("is-admin", Boolean(accessToken) && sessionStorage.getItem("aichat.admin") === "true");
  document.dispatchEvent(new CustomEvent("okki:account"));
}

function logout() {
  accessToken = null;
  sessionStorage.removeItem("aichat.accessToken");
  sessionStorage.removeItem("aichat.admin");
  updateAccount();
}

// 6-0. 로그인 창을 로그인/회원가입 두 가지로 쓰기 위한 코드
function setLoginMode(mode) {
  loginForm.dataset.mode = mode;
  const signup = mode === "signup";
  byId("mk-login-title").textContent = signup ? "회원가입" : "로그인";
  byId("mk-login-submit").textContent = signup ? "가입하고 시작하기" : "로그인";
  byId("mk-login-switch").textContent = signup ? "이미 계정이 있어요. 로그인" : "처음이세요? 회원가입";
  byId("mk-signup-note").hidden = !signup;
  loginForm.elements.password.autocomplete = signup ? "new-password" : "current-password";
  byId("mk-login-status").textContent = "";
}
function openLogin(mode = "login", help) {
  setLoginMode(mode);
  if (help) byId("mk-login-help").textContent = help;
  loginDialog.showModal();
}
byId("mk-login-switch").addEventListener("click", () => setLoginMode(loginForm.dataset.mode === "signup" ? "login" : "signup"));
accountButton.addEventListener("click", () => (accessToken ? (location.hash = "#orders") : openLogin()));
byId("mk-logout").addEventListener("click", () => { logout(); location.hash = "#recommend"; });
byId("mk-login-close").addEventListener("click", () => loginDialog.close());
loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = byId("mk-login-status");
  const submit = loginForm.querySelector('[type="submit"]');
  submit.disabled = true;
  const signup = loginForm.dataset.mode === "signup";
  status.textContent = signup ? "가입하는 중입니다." : "로그인 중입니다.";
  try {
    const result = await api(signup ? "/auth/signup" : "/auth/login", "POST", Object.fromEntries(new FormData(loginForm)));
    accessToken = result.access_token;
    sessionStorage.setItem("aichat.accessToken", accessToken);
    sessionStorage.setItem("aichat.admin", String(Boolean(result.is_admin)));
    status.textContent = "";
    loginDialog.close();
    updateAccount();
    document.dispatchEvent(new CustomEvent("okki:login"));
  } catch (error) {
    if (signup) status.textContent = error.message.startsWith("요청을 처리하지") ? "이메일 형식과 비밀번호(6자 이상)를 확인해 주세요." : error.message;
    else status.textContent = error.message !== "Authentication required." ? "지금 로그인할 수 없습니다. 잠시 뒤 다시 시도해 주세요." : "이메일과 비밀번호를 확인해 주세요.";
  } finally {
    loginForm.elements.password.value = "";
    submit.disabled = false;
  }
});

// 6-1. 상품 이름과 비슷한 음식 사진을 연결하기 위한 변수 (새 상품은 여기에 한 줄 추가)
const kitPhotos = {
  "차돌 된장찌개": "doenjang-jjigae",
  "우삼겹 숙주볶음": "beef-bean-sprouts",
  "아이용 순한 짜장": "jajangmyeon",
  "해물 순두부찌개": "sundubu-jjigae",
  "매콤 닭갈비": "dakgalbi",
  "버섯 들깨 칼국수": "kalguksu",
  "연어 간장 덮밥": "salmon-rice",
  "소불고기 전골": "bulgogi-jeongol",
  "비건 두부 스테이크": "tofu-steak",
  "김치 볶음밥": "kimchi-fried-rice",
};

// 6-2. 사진을 만들고, 사진이 없거나 못 불러오면 그릇 그림으로 대신하기 위한 코드
function kitPhoto(kit) {
  const frame = textElement("div", "🍲", "kit-photo");
  const file = kitPhotos[kit.name];
  if (!file) return frame;
  const image = document.createElement("img");
  image.alt = kit.name + "와 비슷한 음식 사진";
  image.loading = "lazy";
  image.width = 640;
  image.height = 480;
  image.addEventListener("error", () => image.remove());
  image.src = "/assets/kits/" + file + ".jpg";
  frame.append(image);
  return frame;
}

// 6-3. 메뉴에서 고른 화면 하나만 보여 주기 위한 코드 (주소의 # 뒤 이름으로 구분해 뒤로 가기도 됩니다)
const views = ["recommend", "kits", "cook", "compare", "orders", "about"];
function showView() {
  const wanted = location.hash.slice(1);
  const current = views.includes(wanted) ? wanted : "recommend";
  for (const view of views) byId("view-" + view).hidden = view !== current;
  for (const link of document.querySelectorAll("nav [data-view]")) {
    if (link.dataset.view === current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
  document.dispatchEvent(new CustomEvent("okki:view", { detail: current }));
}
window.addEventListener("hashchange", showView);

// 6-4. 매운맛 숫자를 말로 바꾸고, 인분·시간·매운맛을 한 줄로 쓰기 위한 코드
const spicyNames = ["안 매움", "약간 매움", "매움", "아주 매움"];
function kitSummary(kit) {
  return [kit.servings + "인분", kit.cook_min + "분", spicyNames[kit.spicy] || "매운맛 " + kit.spicy].join(" · ");
}

// 6-5. 상품 목록에 보이는 작은 카드를 만들기 위한 코드 (누르면 자세히 보기)
function smallCard(kit) {
  const card = textElement("button", "", "kit-small");
  card.type = "button";
  card.append(
    kitPhoto(kit),
    textElement("strong", kit.name),
    textElement("span", priceFormat.format(kit.price) + "원", "kit-price"),
    textElement("span", kitSummary(kit), "kit-line"),
  );
  card.addEventListener("click", () => openDetail(kit));
  return card;
}

// 6-6. 상품 자세히 보기 창을 열기 위한 코드
const detailDialog = byId("mk-detail");
function openDetail(kit) {
  byId("mk-detail-body").replaceChildren(productCard(kit));
  detailDialog.showModal();
}
byId("mk-detail-close").addEventListener("click", () => detailDialog.close());

// 6-7. 상품 분류 버튼과 분류 조건을 정하기 위한 변수 (분류를 늘릴 때는 여기에 한 줄 추가)
const kitGroups = [
  ["전체", () => true],
  ["국물", (kit) => (kit.tags || "").includes("국물") || /찌개|전골/.test(kit.name)],
  ["안 매운맛", (kit) => kit.spicy === 0],
  ["매콤한 맛", (kit) => kit.spicy >= 2],
  ["15분 이내", (kit) => kit.cook_min <= 15],
  ["혼밥", (kit) => kit.servings === 1],
  ["3인 이상", (kit) => kit.servings >= 3],
];
let kitGroup = kitGroups[0];

// 6-8. 고른 분류의 상품만 다시 그리기 위한 코드
function renderKits() {
  const kits = [...kitsById.values()].filter(kitGroup[1]);
  kitList.replaceChildren(...kits.map(smallCard));
  statusLine.textContent = kits.length ? "" : kitsById.size ? "이 분류에는 상품이 없습니다." : "등록된 밀키트 상품이 없습니다.";
}
for (const group of kitGroups) {
  const button = textElement("button", group[0], "kit-filter");
  button.type = "button";
  button.setAttribute("aria-pressed", String(group === kitGroup));
  button.addEventListener("click", () => {
    kitGroup = group;
    for (const other of byId("kit-filters").children) other.setAttribute("aria-pressed", String(other === button));
    if (kitsById.size) renderKits();
  });
  byId("kit-filters").append(button);
}

// 6-9. 첫 화면에 보여 줄 대표 상품을 정하기 위한 변수 (바꾸려면 이름만 고치면 됩니다)
const featuredNames = ["차돌 된장찌개", "해물 순두부찌개", "매콤 닭갈비", "버섯 들깨 칼국수", "김치 볶음밥"];

// 6-10. 대표 상품 줄을 그리기 위한 코드 (목록에 없는 상품은 건너뜁니다)
function renderStrip() {
  const kits = featuredNames.map((name) => [...kitsById.values()].find((kit) => kit.name === name)).filter(Boolean);
  byId("kit-strip-list").replaceChildren(...kits.map(smallCard));
  byId("kit-strip").hidden = kits.length === 0;
}

// 7. 자세히 보기와 추천에 쓰는 큰 카드 한 장을 만들기 위한 코드
function productCard(kit) {
  const card = textElement("article", "", "kit-card");
  const tags = textElement("div", "", "kit-tags");
  for (const tag of (kit.tags || "").split(",").map((value) => value.trim()).filter(Boolean)) {
    tags.append(textElement("span", tag, "kit-tag"));
  }
  const cookButton = textElement("button", "이걸로 조리 질문", "secondary");
  cookButton.type = "button";
  cookButton.addEventListener("click", () => startCooking(kit));
  const promoButton = textElement("button", "📣 홍보 문구 만들기", "secondary promo-button");
  promoButton.type = "button";
  promoButton.addEventListener("click", () => { detailDialog.close(); openPromo(kit); });
  const cartButton = textElement("button", "🛒 담기", "button cart-add");
  cartButton.type = "button";
  cartButton.addEventListener("click", () => window.okki.addToCart(kit, cartButton));
  const cardActions = textElement("div", "", "kit-actions");
  cardActions.append(cartButton, cookButton, promoButton);
  card.append(
    kitPhoto(kit),
    textElement("h3", kit.name),
    textElement("p", priceFormat.format(kit.price) + "원", "kit-price"),
    textElement("p", kitSummary(kit), "kit-line"),
    tags,
    textElement("p", "알레르기 표시: " + ((kit.allergens || "").trim() || "등록된 표시 없음"), "kit-allergens"),
    cardActions,
  );
  return card;
}

// 8. 상품 목록을 불러오기 위한 코드 (성공·빈 목록·오류 구분)
async function loadKits() {
  moreButton.hidden = retryButton.hidden = true;
  kitList.setAttribute("aria-busy", "true");
  statusLine.textContent = "상품 목록을 불러오는 중입니다.";
  try {
    const kits = await api("/mealkit/kits?offset=" + offset + "&limit=" + (pageSize + 1));
    const page = kits.slice(0, pageSize);
    for (const kit of page) kitsById.set(kit.kit_id, kit);
    offset += page.length;
    renderKits();
    renderStrip();
    renderCookOptions();
    moreButton.hidden = kits.length <= pageSize;
    renderChart();
  } catch {
    statusLine.textContent = "밀키트 상품을 불러오지 못했습니다. 서버가 켜져 있는지 확인해 주세요.";
    retryButton.hidden = false;
  } finally {
    kitList.setAttribute("aria-busy", "false");
  }
}

// 9. 쉼표로 적은 글을 목록으로 바꾸기 위한 코드
function splitList(value) {
  return value.split(",").map((item) => item.trim()).filter(Boolean).slice(0, 20);
}

// 10. AI 추천을 요청하고 카드로 보여 주기 위한 코드
const recommendForm = byId("recommend-form");
const recommendStatus = byId("recommend-status");
const recommendResult = byId("recommend-result");
const recommendTip = byId("recommend-tip");

recommendForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = recommendForm.elements;
  const submit = byId("recommend-submit");
  const payload = {
    question: form.question.value.trim(),
    provider: form.provider.value,
    people: Number(form.people.value),
    max_min: Number(form.max_min.value),
    spicy_ok: form.spicy_ok.checked,
    likes: splitList(form.likes.value),
    dislikes: splitList(form.dislikes.value),
  };
  submit.disabled = true;
  byId("recommend-again").hidden = true;
  recommendStatus.textContent = "AI가 밀키트를 고르는 중입니다. 잠시만 기다려 주세요.";
  recommendResult.replaceChildren();
  recommendTip.hidden = true;
  try {
    const result = await api("/mealkit/recommend", "POST", payload);
    recommendStatus.textContent = result.picks.length ? "" : "조건에 맞는 추천이 없습니다. 조건을 넓혀 보세요.";
    for (const pick of result.picks) {
      const kit = kitsById.get(pick.kit_id) || { kit_id: pick.kit_id, name: "상품 " + pick.kit_id, price: 0, servings: "-", cook_min: "-", spicy: "-", tags: "", allergens: "" };
      const card = productCard(kit);
      card.classList.add("pick-card");
      card.querySelector("h3").after(textElement("p", "추천 이유: " + pick.reason, "pick-reason"));
      recommendResult.append(card);
    }
    recommendTip.replaceChildren(...answerParts(result.tip));
    recommendTip.hidden = !result.tip;
    // 추천이 나오면 입력칸을 접어 결과가 바로 보이게 합니다.
    recommendForm.hidden = result.picks.length > 0;
    byId("recommend-again").hidden = !recommendForm.hidden;
  } catch (error) {
    recommendStatus.textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});

// 10-1. 접어 둔 입력칸을 다시 펴기 위한 코드
byId("recommend-again").addEventListener("click", () => {
  recommendForm.hidden = false;
  byId("recommend-again").hidden = true;
  recommendResult.replaceChildren();
  recommendTip.hidden = true;
  recommendForm.elements.people.focus();
});
// 접힌 칸에 빠진 내용이 있으면 펼쳐서 알려 줍니다.
recommendForm.elements.question.addEventListener("invalid", () => { byId("recommend-more").open = true; });

// 11. 조리 도우미를 시작하고 질문을 주고받기 위한 코드
const cookKit = byId("cook-kit");
const cookLog = byId("cook-log");
const cookForm = byId("cook-form");
const cookStatus = byId("cook-status");

// 11-1. 상품 고르기 칸을 채우기 위한 코드
function renderCookOptions() {
  const options = [...kitsById.values()].map((kit) => new Option(kit.name, kit.kit_id));
  cookKit.replaceChildren(new Option("상품을 골라 주세요", ""), ...options);
  cookKit.value = selectedKit ? String(selectedKit.kit_id) : "";
}

// 11-2. 상품이 바뀌면 화면의 대화를 비우고 새로 시작하기 위한 코드
function selectKit(kit) {
  selectedKit = kit;
  cookKit.value = kit ? String(kit.kit_id) : "";
  cookLog.replaceChildren();
  cookStatus.textContent = "";
}
cookKit.addEventListener("change", () => selectKit(kitsById.get(Number(cookKit.value)) || null));

function startCooking(kit) {
  if (detailDialog.open) detailDialog.close();
  if (!selectedKit || selectedKit.kit_id !== kit.kit_id) selectKit(kit);
  location.hash = "cook";
  showView();
  cookForm.elements.question.focus();
}

function addMessage(who, text) {
  const bubble = textElement("div", "", "mk-msg mk-" + who);
  bubble.append(textElement("span", who === "me" ? "나" : "도우미", "mk-who"), ...(who === "ai" ? answerParts(text) : [textElement("p", text)]));
  cookLog.append(bubble);
  cookLog.scrollTop = cookLog.scrollHeight;
}

cookForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!selectedKit) {
    cookStatus.textContent = "먼저 밀키트를 골라 주세요.";
    cookKit.focus();
    return;
  }
  const askedKit = selectedKit;
  const input = cookForm.elements.question;
  const question = input.value.trim();
  if (!question) return;
  const submit = byId("cook-submit");
  submit.disabled = true;
  addMessage("me", question);
  input.value = "";
  cookStatus.textContent = "답변을 만드는 중입니다.";
  try {
    const result = await api("/mealkit/cook", "POST", { kit_id: askedKit.kit_id, question, provider: recommendForm.elements.provider.value });
    if (askedKit !== selectedKit) return; // 기다리는 동안 다른 상품을 골랐으면 늦은 답은 버립니다.
    addMessage("ai", result.answer);
    cookStatus.textContent = "";
  } catch (error) {
    if (askedKit === selectedKit) cookStatus.textContent = error.message;
  } finally {
    submit.disabled = false;
    input.focus();
  }
});

// 13. 상품 비교 막대그래프를 그리기 위한 변수
const chartBox = byId("kit-chart");
let chartMetric = "cook_min";
const chartLabels = { cook_min: (kit) => kit.cook_min + "분", price: (kit) => priceFormat.format(kit.price) + "원" };

// 14. 불러온 상품으로 막대그래프를 다시 그리기 위한 코드
function renderChart() {
  const kits = [...kitsById.values()].sort((a, b) => a[chartMetric] - b[chartMetric]);
  const max = Math.max(1, ...kits.map((kit) => kit[chartMetric]));
  chartBox.replaceChildren();
  for (const kit of kits) {
    const row = textElement("div", "", "chart-row");
    const track = textElement("div", "", "chart-track");
    const bar = textElement("div", "", "chart-bar spicy-" + kit.spicy);
    bar.style.width = Math.max(4, (kit[chartMetric] / max) * 100) + "%";
    track.append(bar);
    row.append(textElement("span", kit.name, "chart-name"), track, textElement("span", chartLabels[chartMetric](kit), "chart-value"));
    chartBox.append(row);
  }
  chartBox.setAttribute("aria-label", (chartMetric === "price" ? "가격" : "조리 시간") + " 비교 그래프, 상품 " + kits.length + "개");
}

// 15. 그래프 기준(조리 시간·가격)을 바꾸기 위한 코드
for (const tab of document.querySelectorAll(".chart-tab")) {
  tab.addEventListener("click", () => {
    chartMetric = tab.dataset.metric;
    byId("chart-title").textContent = chartMetric === "price" ? "뭐가 더 알뜰할까?" : "뭐가 더 빠를까?";
    for (const other of document.querySelectorAll(".chart-tab")) other.setAttribute("aria-pressed", String(other === tab));
    renderChart();
  });
}

// 16. 홍보 문구 창에서 쓰는 요소와 선택한 상품을 기억하기 위한 변수
const promoDialog = byId("mk-promo");
const promoStatus = byId("mk-promo-status");
const promoResult = byId("mk-promo-result");
const promoRetry = byId("mk-promo-retry");
let promoKit = null;
let promoRequest = 0;

// 17. 채널별 문구와 복사 버튼을 한 칸으로 만들기 위한 코드
function promoBox(label, text) {
  const box = textElement("section", "", "mk-promo-box");
  const copy = textElement("button", "복사", "secondary");
  copy.type = "button";
  copy.setAttribute("aria-label", label + " 문구 복사");
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text);
      promoStatus.textContent = label + " 문구를 복사했습니다.";
    } catch {
      promoStatus.textContent = "자동 복사가 안 됩니다. 문구를 직접 선택해 복사해 주세요.";
    }
  });
  const head = textElement("div", "", "mk-promo-head");
  head.append(textElement("h3", label), copy);
  box.append(head, textElement("p", text, "mk-promo-text"));
  return box;
}

// 18. 서버에 홍보 문구를 요청하기 위한 코드 (창을 닫거나 다른 상품을 열면 늦게 온 답은 버립니다)
async function makePromo() {
  const request = ++promoRequest;
  promoRetry.disabled = true;
  promoResult.replaceChildren();
  promoStatus.textContent = "AI가 홍보 문구를 쓰는 중입니다. 잠시만 기다려 주세요.";
  try {
    const result = await api("/mealkit/promo", "POST", { kit_id: promoKit.kit_id, provider: recommendForm.elements.provider.value });
    if (request !== promoRequest) return;
    promoResult.append(promoBox("인스타그램", result.instagram), promoBox("당근", result.daangn));
    promoStatus.textContent = "";
  } catch (error) {
    if (request === promoRequest) promoStatus.textContent = error.message;
  } finally {
    if (request === promoRequest) promoRetry.disabled = false;
  }
}

function openPromo(kit) {
  promoKit = kit;
  byId("mk-promo-title").textContent = kit.name + " 홍보 문구";
  promoDialog.showModal();
  void makePromo();
}

promoRetry.addEventListener("click", makePromo);
byId("mk-promo-close").addEventListener("click", () => promoDialog.close());
promoDialog.addEventListener("close", () => { promoRequest += 1; });

// 11-9. 장바구니·주문 화면(shop.js)과 함께 쓰는 도구를 모아 두기 위한 코드
window.okki = {
  api, textElement, priceFormat, kitPhoto, kitSummary, kitsById, openLogin,
  token: () => accessToken,
  addToCart: () => {},  // shop.js가 불러와지면 실제 담기 기능으로 바뀝니다.
};

// 12. 처음 화면을 준비하기 위한 코드
moreButton.addEventListener("click", loadKits);
retryButton.addEventListener("click", loadKits);
updateAccount();
showView();
void loadKits();
