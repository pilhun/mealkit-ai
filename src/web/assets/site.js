"use strict";

const byId = (id) => document.getElementById(id);
const page = location.pathname;
const account = byId("account-button");
const loginDialog = byId("login-dialog");
const loginForm = byId("login-form");
let accessToken = sessionStorage.getItem("aichat.accessToken");
let admin = sessionStorage.getItem("aichat.admin") === "true";
account.textContent = accessToken ? "로그아웃" : "로그인";

function clearLogin() {
  sessionStorage.removeItem("aichat.accessToken");
  sessionStorage.removeItem("aichat.admin");
  location.reload();
}

account.addEventListener("click", () => {
  if (accessToken) clearLogin();
  else loginDialog.showModal();
});
byId("close-login").addEventListener("click", () => loginDialog.close());
loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = loginForm.querySelector('[type="submit"]');
  const status = byId("login-status");
  if (submit.disabled) return;
  submit.disabled = true;
  status.textContent = "로그인 중입니다.";
  try {
    const login = await request("/auth/login", "POST", Object.fromEntries(new FormData(loginForm)));
    accessToken = login.access_token;
    admin = login.is_admin;
    sessionStorage.setItem("aichat.accessToken", accessToken);
    sessionStorage.setItem("aichat.admin", String(admin));
    account.textContent = "로그아웃";
    status.textContent = "";
    loginDialog.close();
    document.dispatchEvent(new Event("aichat:login"));
  } catch (error) {
    status.textContent = error.message;
  } finally {
    loginForm.elements.password.value = "";
    submit.disabled = false;
  }
});

document.querySelectorAll("[data-nav]").forEach((link) => {
  if (link.getAttribute("href") === page) link.setAttribute("aria-current", "page");
});

async function request(path, method = "GET", payload) {
  const options = { method, headers: { Accept: "application/json" } };
  if (accessToken && path !== "/auth/login" && method !== "GET") {
    options.headers.Authorization = "Bearer " + accessToken;
  }
  if (payload !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(payload);
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("네트워크 연결을 확인한 뒤 다시 시도해 주세요.");
  }
  if (!response.ok) {
    if (response.status === 401) {
      if (path !== "/auth/login" && accessToken) clearLogin();
      throw new Error(path === "/auth/login" ? "이메일과 비밀번호를 확인해 주세요." : "로그인해 주세요.");
    }
    if (response.status === 403) throw new Error("관리자 권한이 필요한 작업입니다.");
    if (response.status === 429) throw new Error("요청이 많습니다. 잠시 후 다시 시도해 주세요.");
    if (response.status === 502) throw new Error("AI가 응답하지 않았습니다. 잠시 후 다시 시도해 주세요.");
    if (response.status === 503) throw new Error("서비스에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.");
    if (response.status === 422) throw new Error("입력값을 확인해 주세요.");
    if (response.status === 404) throw new Error("요청한 항목을 찾을 수 없습니다.");
    throw new Error("요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.");
  }
  return response.json();
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function startChat() {
  const form = byId("chat-form");
  const messages = byId("messages");
  const status = byId("chat-status");
  const questionInput = byId("question");
  const send = form.querySelector("button");
  const questionLength = byId("question-count");
  const intro = byId("chat-intro");
  const updateCount = () => {
    questionLength.textContent = questionInput.value.length.toLocaleString("ko-KR") + " / 4,000";
  };
  const updateLogin = () => {
    intro.textContent = accessToken ? "질문을 입력하면 AI가 답변합니다." : "로그인한 뒤 AI에게 질문할 수 있습니다.";
  };
  updateLogin();
  questionInput.addEventListener("input", updateCount);
  document.addEventListener("aichat:login", () => {
    updateLogin();
    questionInput.focus();
  });
  document.querySelectorAll("[data-prompt]").forEach((button) => {
    button.addEventListener("click", () => {
      if (send.disabled) return;
      questionInput.value = button.dataset.prompt;
      updateCount();
      questionInput.focus();
    });
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (send.disabled) return;
    if (!accessToken) {
      loginDialog.showModal();
      return;
    }
    const question = questionInput.value.trim();
    if (!question) {
      status.textContent = "질문을 입력해 주세요.";
      return;
    }
    send.disabled = true;
    questionInput.readOnly = true;
    send.textContent = "응답 대기";
    status.textContent = "답변을 기다리는 중입니다.";
    try {
      const answer = await request("/aichat/", "POST", { question });
      byId("chat-empty")?.remove();
      messages.append(
        element("p", "나 · " + question, "bubble user"),
        element("p", "AI · " + answer, "bubble")
      );
      messages.scrollTop = messages.scrollHeight;
      questionInput.value = "";
      updateCount();
      status.textContent = "";
    } catch (error) {
      status.textContent = error.message;
    } finally {
      questionInput.readOnly = false;
      send.disabled = false;
      send.textContent = "보내기";
      questionInput.focus();
    }
  });
}

const board = {
  title: "게시판", singular: "게시글", endpoint: "/board", titleField: "title",
  fields: [
    { name: "title", label: "제목" },
    { name: "content", label: "내용", multiline: true },
  ],
};
const items = {
  title: "상품 관리", singular: "상품", endpoint: "/item", titleField: "name",
  fields: [
    { name: "name", label: "상품명" },
    { name: "price", label: "가격", numeric: true, step: "1", max: "2147483647" },
    { name: "rate", label: "요율", numeric: true, step: "0.01", max: "999.99" },
  ],
};

function startRecords(config) {
  const add = byId("add-record");
  const list = byId("record-list");
  const status = byId("records-status");
  const dialog = byId("record-dialog");
  const form = byId("record-form");
  const fields = byId("record-fields");
  const formStatus = byId("form-status");
  const close = byId("close-dialog");
  const save = byId("save-record");
  const pages = byId("record-pages");
  const previous = byId("previous-page");
  const next = byId("next-page");
  const pageNumber = byId("page-number");
  const deleteDialog = byId("delete-dialog");
  const deleteForm = byId("delete-form");
  const deleteStatus = byId("delete-status");
  const deleteButton = deleteForm.querySelector('[type="submit"]');
  const cancelDelete = byId("cancel-delete");
  const pageSize = 50;
  let offset = 0;
  let editingId = null;
  let deletingId = null;

  byId("records-title").textContent = config.title;
  add.textContent = config === items ? "상품 등록" : "게시글 작성";
  function updatePermissions() {
    add.hidden = !(accessToken && admin);
    byId("records-intro").textContent = add.hidden
      ? "등록된 " + config.singular + "을 조회할 수 있습니다. 등록과 변경은 관리자 권한이 필요합니다."
      : config.singular + "을 조회하고 관리할 수 있습니다.";
  }
  updatePermissions();

  function openEditor(record) {
    editingId = record ? String(record.id) : null;
    byId("dialog-title").textContent = editingId ? config.singular + " 수정" : add.textContent;
    formStatus.textContent = "";
    fields.replaceChildren();
    for (const field of config.fields) {
      const input = document.createElement(field.multiline ? "textarea" : "input");
      input.id = "field-" + field.name;
      input.name = field.name;
      input.required = true;
      input.value = record?.[field.name] ?? "";
      if (field.multiline) input.rows = 6;
      if (field.numeric) {
        input.type = "number";
        input.min = "0";
        input.max = field.max;
        input.step = field.step;
      }
      const label = element("label", field.label);
      label.htmlFor = input.id;
      fields.append(label, input);
    }
    dialog.showModal();
  }

  function recordActions(record) {
    const title = record[config.titleField];
    const actions = element("div", "", "actions");
    const edit = element("button", "수정", "secondary");
    const remove = element("button", "삭제", "danger");
    edit.type = remove.type = "button";
    edit.setAttribute("aria-label", title + " 수정");
    remove.setAttribute("aria-label", title + " 삭제");
    edit.addEventListener("click", () => openEditor(record));
    remove.addEventListener("click", () => {
      deletingId = String(record.id);
      byId("delete-title").textContent = config.singular + " 삭제";
      byId("delete-target").textContent = "“" + title + "” 항목을 삭제할까요?";
      deleteStatus.textContent = "";
      deleteDialog.showModal();
    });
    actions.append(edit, remove);
    return actions;
  }

  function renderRecords(records) {
    const canEdit = accessToken && admin;
    if (config === board) {
      list.replaceChildren(...records.map((record) => {
        const article = element("article", "", "record");
        const details = document.createElement("details");
        const summary = document.createElement("summary");
        summary.append(element("h2", record.title));
        details.append(summary, element("p", record.content));
        article.append(details);
        if (canEdit) article.append(recordActions(record));
        return article;
      }));
      return;
    }
    if (!records.length) {
      list.replaceChildren();
      return;
    }
    const table = element("table", "", "inventory");
    table.setAttribute("role", "table");
    table.append(element("caption", "상품 목록", "sr-only"));
    const header = table.createTHead().insertRow();
    const columns = canEdit ? ["상품명", "가격", "요율", "관리"] : ["상품명", "가격", "요율"];
    for (const title of columns) {
      const cell = element("th", title);
      cell.scope = "col";
      header.append(cell);
    }
    const body = table.createTBody();
    const price = new Intl.NumberFormat("ko-KR");
    for (const record of records) {
      const row = body.insertRow();
      const values = [record.name, price.format(record.price) + "원", String(record.rate)];
      values.forEach((value, index) => {
        const cell = row.insertCell();
        const label = element("span", columns[index], "cell-label");
        label.setAttribute("aria-hidden", "true");
        cell.append(label, element("span", value));
      });
      if (canEdit) row.insertCell().append(recordActions(record));
    }
    list.replaceChildren(table);
  }

  let latestLoad = 0;
  async function loadRecords(notice = "") {
    const loadId = ++latestLoad;
    pages.hidden = true;
    status.textContent = "목록을 불러오는 중입니다.";
    try {
      const records = await request(config.endpoint + "/getall?offset=" + offset + "&limit=" + (pageSize + 1));
      if (loadId !== latestLoad) return;
      if (!records.length && offset > 0) {
        offset -= pageSize;
        return loadRecords(notice);
      }
      renderRecords(records.slice(0, pageSize));
      previous.disabled = offset === 0;
      next.disabled = records.length <= pageSize;
      pages.hidden = previous.disabled && next.disabled;
      pageNumber.textContent = (offset / pageSize + 1) + " 페이지";
      status.textContent = notice || (records.length ? "" : "아직 등록된 항목이 없습니다.");
    } catch (error) {
      if (loadId !== latestLoad) return;
      list.replaceChildren();
      status.textContent = [notice, error.message].filter(Boolean).join(" ") + " ";
      const retry = element("button", "다시 불러오기", "secondary");
      retry.type = "button";
      retry.addEventListener("click", () => void loadRecords());
      status.append(retry);
    }
  }

  document.addEventListener("aichat:login", () => {
    updatePermissions();
    void loadRecords();
  });
  cancelDelete.addEventListener("click", () => deleteDialog.close());
  deleteDialog.addEventListener("cancel", (event) => {
    if (deleteButton.disabled) event.preventDefault();
  });
  deleteForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (deleteButton.disabled || deletingId === null) return;
    cancelDelete.disabled = deleteButton.disabled = true;
    deleteStatus.textContent = "삭제 중입니다.";
    try {
      await request(config.endpoint + "/delete/" + encodeURIComponent(deletingId), "DELETE");
      deleteDialog.close();
      void loadRecords("삭제했습니다.");
    } catch (error) {
      deleteStatus.textContent = error.message;
    } finally {
      cancelDelete.disabled = deleteButton.disabled = false;
    }
  });
  previous.addEventListener("click", () => {
    offset -= pageSize;
    void loadRecords();
  });
  next.addEventListener("click", () => {
    offset += pageSize;
    void loadRecords();
  });
  add.addEventListener("click", () => openEditor());
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => {
    if (save.disabled) event.preventDefault();
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (save.disabled) return;
    const values = Object.fromEntries(new FormData(form));
    for (const field of config.fields) {
      const value = values[field.name].trim();
      if (!value) {
        formStatus.textContent = field.label + " 항목을 입력해 주세요.";
        return;
      }
      values[field.name] = field.numeric ? Number(value) : value;
    }
    close.disabled = save.disabled = true;
    formStatus.textContent = "저장 중입니다.";
    try {
      const path = editingId
        ? config.endpoint + "/modify/" + encodeURIComponent(editingId)
        : config.endpoint + "/create";
      await request(path, editingId ? "PUT" : "POST", values);
      dialog.close();
      if (!editingId) offset = 0;
      void loadRecords("저장했습니다.");
    } catch (error) {
      formStatus.textContent = error.message;
    } finally {
      close.disabled = save.disabled = false;
    }
  });

  loadRecords();
}

if (page === "/ui/chat") {
  document.title = "AI 채팅 · aichat";
  byId("chat").hidden = false;
  startChat();
} else if (page === "/ui/board" || page === "/ui/items") {
  const config = page === "/ui/board" ? board : items;
  document.title = config.title + " · aichat";
  byId("records").hidden = false;
  startRecords(config);
} else {
  byId("home").hidden = false;
}
