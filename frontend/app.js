const messagesEl = document.getElementById("messages");
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const approval = document.getElementById("approve-external");
const sendButton = document.getElementById("send-button");
const errorEl = document.getElementById("error-message");
const conversationList = document.getElementById("conversation-list");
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
  if (!response.ok) throw new Error(data.detail || "Request failed");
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
    welcome.innerHTML = '<div class="welcome-icon">A</div><h2>How can I help?</h2><p>Ask me about engineering, software, research, or whatever you are working on.</p>';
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
  sendButton.textContent = "Thinking…";
  try {
    const result = await api("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        conversation_id: activeConversation,
        message,
        approve_external: true,
      }),
    });
    addMessage("assistant", result.reply);
    await refreshConversations();
  } catch (error) {
    showError(error);
  } finally {
    sendButton.disabled = false;
    sendButton.textContent = "Send ↑";
    approval.checked = false;
    input.focus();
  }
});

function showError(error) {
  errorEl.textContent = error.message || "Something went wrong.";
}

async function start() {
  const health = await api("/api/health");
  document.getElementById("provider-status").textContent =
    health.api_key_configured ? "OpenAI configured" : "OpenAI key not configured";
  await refreshConversations();
  const items = await api("/api/conversations");
  if (items.length) await openConversation(items[0].id);
  else await newConversation();
}
start().catch(showError);
