const messagesEl = document.getElementById("messages");
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const approval = document.getElementById("approve-external");
const sensitiveApproval = document.getElementById("approve-sensitive");
const sendButton = document.getElementById("send-button");
const errorEl = document.getElementById("error-message");
const conversationList = document.getElementById("conversation-list");
const privacyStatus = document.getElementById("privacy-status");
let activeConversation = null;

function addMessage(role, content) {
  const welcome = messagesEl.querySelector(".welcome");
  if (welcome) welcome.remove();
  const node = document.createElement("article");
  node.className = "message " + role;
  const label = document.createElement("div");
  label.className = "message-label";
  label.textContent = role === "user" ? "YOU" : "A.L.B.E.R.T.";
  const body = document.createElement("div");
  body.textContent = content;
  node.append(label, body);
  messagesEl.append(node);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(typeof data.detail === "string" ? data.detail : data.detail?.message || "Request failed");
    error.code = data.detail?.code;
    throw error;
  }
  return data;
}

async function refreshConversations() {
  const items = await api("/api/conversations");
  conversationList.replaceChildren();
  items.forEach(item => {
    const button = document.createElement("button");
    button.className = "conversation" + (item.id === activeConversation ? " active" : "");
    button.textContent = item.title;
    button.title = item.title;
    button.addEventListener("click", () => openConversation(item.id));
    conversationList.append(button);
  });
}

async function newConversation() {
  const item = await api("/api/conversations", {
    method: "POST", body: JSON.stringify({ title: "New conversation" }),
  });
  activeConversation = item.id;
  messagesEl.replaceChildren();
  await refreshConversations();
}

async function openConversation(id) {
  activeConversation = id;
  const items = await api("/api/conversations/" + encodeURIComponent(id) + "/messages");
  messagesEl.replaceChildren();
  if (!items.length) {
    const welcome = document.createElement("div");
    welcome.className = "welcome";
    const mark = document.createElement("div");
    mark.className = "welcome-icon";
    mark.textContent = "A";
    const heading = document.createElement("h2");
    heading.textContent = "How can I help?";
    const paragraph = document.createElement("p");
    paragraph.textContent = "English, മലയാളം, Manglish — speak naturally. Your data stays local unless you approve an external request.";
    welcome.append(mark, heading, paragraph);
    messagesEl.append(welcome);
  } else {
    items.forEach(item => addMessage(item.role, item.content));
  }
  await refreshConversations();
}

document.getElementById("new-chat").addEventListener("click", () => newConversation().catch(showError));
form.addEventListener("submit", async event => {
  event.preventDefault();
  errorEl.textContent = "";
  const message = input.value.trim();
  if (!message) return;
  if (!approval.checked) {
    errorEl.textContent = "Please approve this individual request before it is sent to OpenAI.";
    return;
  }
  if (!activeConversation) await newConversation();
  addMessage("user", message);
  input.value = "";
  sendButton.disabled = true;
  sendButton.textContent = "Inspecting…";
  privacyStatus.textContent = "Inspecting message and recent context locally…";
  try {
    const result = await api("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        conversation_id: activeConversation,
        message,
        approve_external: true,
        approve_sensitive: sensitiveApproval.checked,
      }),
    });
    privacyStatus.textContent = result.privacy?.redacted_categories?.length
      ? "Privacy inspection complete · redacted: " + result.privacy.redacted_categories.join(", ") + " · OpenAI"
      : "Privacy inspection complete · OpenAI";
    addMessage("assistant", result.reply);
    await refreshConversations();
  } catch (error) {
    if (error.code === "sensitive_confirmation_required") {
      sensitiveApproval.focus();
      errorEl.textContent = error.message + " Tick the sensitive-information confirmation and send again if you consent.";
    } else {
      showError(error);
    }
    privacyStatus.textContent = "Request stopped · no response received";
  } finally {
    sendButton.disabled = false;
    sendButton.textContent = "Send ↑";
    approval.checked = false;
    sensitiveApproval.checked = false;
    input.focus();
  }
});

function showError(error) {
  errorEl.textContent = error.message || "Something went wrong.";
}

async function start() {
  const health = await api("/api/health");
  document.getElementById("provider-status").textContent =
    health.api_key_configured ? "OpenAI configured · privacy gateway on" : "OpenAI key not configured";
  await refreshConversations();
  const items = await api("/api/conversations");
  if (items.length) await openConversation(items[0].id);
  else await newConversation();
}
start().catch(showError);
