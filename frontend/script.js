const API_BASE_URL = "http://127.0.0.1:8000";

const fileInput = document.getElementById("fileInput");
const uploadButton = document.getElementById("uploadButton");
const uploadStatus = document.getElementById("uploadStatus");
const documentList = document.getElementById("documentList");
const questionForm = document.getElementById("questionForm");
const questionInput = document.getElementById("questionInput");
const sendButton = document.getElementById("sendButton");
const chatMessages = document.getElementById("chatMessages");
const welcome = document.getElementById("welcome");
const apiStatus = document.getElementById("apiStatus");
const newChatButton = document.getElementById("newChatButton");

const uploadedFileNames = new Set();

function setApiStatus(isOnline, text) {
  apiStatus.innerHTML = `
    <span class="status-dot ${isOnline ? "online" : "offline"}"></span>
    <span>${text}</span>
  `;
}

async function checkApi() {
  try {
    const response = await fetch(`${API_BASE_URL}/docs`);
    setApiStatus(response.ok, response.ok ? "API connected" : "API unavailable");
  } catch {
    setApiStatus(false, "API not connected");
  }
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (character) => {
    const replacements = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;"
    };

    return replacements[character];
  });
}

/*
  Supports basic Markdown:
  - **bold**
  - *italic*
  - `inline code`
  - line breaks

  The text is escaped before formatting, so answer text is not treated
  as arbitrary HTML.
*/
function renderMarkdown(text) {
  let html = escapeHtml(text);

  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  html = html.replace(/\n/g, "<br>");

  return html;
}

function showWelcomeIfNeeded() {
  if (!welcome) return;
  welcome.style.display = chatMessages.children.length > 0 ? "none" : "block";
}

function getSourceLabel(source, index) {
  if (typeof source === "string") {
    return `${index + 1}. ${source}`;
  }

  if (!source || typeof source !== "object") {
    return `${index + 1}. Source unavailable`;
  }

  const sourceId =
    source.source_id ??
    source.source_number ??
    source.id ??
    source.number;

  const filename =
    source.filename ??
    source.file_name ??
    source.source ??
    source.document ??
    source.name ??
    "Unknown document";

  const page =
    source.page ??
    source.page_number ??
    source.page_num;

  let label = "";

  if (sourceId !== undefined && sourceId !== null && sourceId !== "") {
    const idText = String(sourceId);
    label = idText.startsWith("Source ") ? idText : `Source ${idText}`;
  } else {
    label = `Source ${index + 1}`;
  }

  if (page !== undefined && page !== null && page !== "") {
    return `${label}: ${filename} — page ${page}`;
  }

  return `${label}: ${filename}`;
}

function addMessage(role, text, sources = []) {
  const message = document.createElement("div");
  message.className = `message ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.textContent = role === "user" ? "You" : "✦";

  const content = document.createElement("div");
  content.className = "message-content";

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";

  if (role === "assistant") {
    bubble.innerHTML = renderMarkdown(text);
  } else {
    bubble.textContent = text;
  }

  content.appendChild(bubble);

  if (role === "assistant" && Array.isArray(sources) && sources.length > 0) {
    const sourceBox = document.createElement("div");
    sourceBox.className = "sources";

    const title = document.createElement("div");
    title.className = "sources-title";
    title.textContent = "Sources";
    sourceBox.appendChild(title);

    sources.forEach((source, index) => {
      const item = document.createElement("div");
      item.className = "source-item";
      item.textContent = getSourceLabel(source, index);
      sourceBox.appendChild(item);
    });

    content.appendChild(sourceBox);
  }

  message.appendChild(avatar);
  message.appendChild(content);
  chatMessages.appendChild(message);

  showWelcomeIfNeeded();
  message.scrollIntoView({ behavior: "smooth", block: "end" });

  return message;
}

function renderDocument(filename) {
  if (uploadedFileNames.has(filename)) return;

  uploadedFileNames.add(filename);

  const item = document.createElement("div");
  item.className = "document-item";

  const extension = filename.split(".").pop().toUpperCase();

  const icon = document.createElement("div");
  icon.className = "file-icon";
  icon.textContent = extension;

  const name = document.createElement("span");
  name.textContent = filename;

  item.appendChild(icon);
  item.appendChild(name);
  documentList.appendChild(item);
}

uploadButton.addEventListener("click", () => {
  fileInput.click();
});

fileInput.addEventListener("change", async () => {
  const file = fileInput.files[0];

  if (!file) return;

  const allowedExtensions = [".pdf", ".docx", ".txt"];
  const validFile = allowedExtensions.some((extension) =>
    file.name.toLowerCase().endsWith(extension)
  );

  if (!validFile) {
    uploadStatus.textContent = "Please select a PDF, DOCX, or TXT file.";
    fileInput.value = "";
    return;
  }

  const formData = new FormData();
  formData.append("file", file);

  uploadButton.disabled = true;
  uploadStatus.textContent = `Uploading ${file.name}…`;

  try {
    const response = await fetch(`${API_BASE_URL}/upload`, {
      method: "POST",
      body: formData
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(
        result.detail || result.message || "Upload failed."
      );
    }

    renderDocument(file.name);
    uploadStatus.textContent = `${file.name} uploaded successfully.`;

    addMessage(
      "assistant",
      `I’ve received **${file.name}**. You can ask me questions about it now.`
    );
  } catch (error) {
    uploadStatus.textContent = `Upload failed: ${error.message}`;
  } finally {
    uploadButton.disabled = false;
    fileInput.value = "";
  }
});

questionForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const question = questionInput.value.trim();

  if (!question) return;

  addMessage("user", question);

  questionInput.value = "";
  questionInput.style.height = "auto";
  sendButton.disabled = true;

  const typingMessage = addMessage("assistant", "Searching your documents…");
  typingMessage.querySelector(".message-bubble").classList.add("typing");

  try {
    const response = await fetch(`${API_BASE_URL}/ask`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ question })
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(
        result.detail || result.message || "Question failed."
      );
    }

    typingMessage.remove();

    const answer =
      result.answer ||
      result.response ||
      "The API returned no answer.";

    const sources = Array.isArray(result.sources) ? result.sources : [];

    addMessage("assistant", answer, sources);
  } catch (error) {
    typingMessage.remove();

    addMessage(
      "assistant",
      `I couldn’t get an answer from the API. ${error.message}\n\nCheck that FastAPI is running.`
    );
  } finally {
    sendButton.disabled = false;
    questionInput.focus();
  }
});

questionInput.addEventListener("input", () => {
  questionInput.style.height = "auto";
  questionInput.style.height =
    `${Math.min(questionInput.scrollHeight, 150)}px`;
});

questionInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    questionForm.requestSubmit();
  }
});

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => {
    questionInput.value = button.textContent.trim();
    questionInput.focus();
  });
});

newChatButton.addEventListener("click", () => {
  chatMessages.innerHTML = "";
  questionInput.value = "";
  questionInput.style.height = "auto";
  showWelcomeIfNeeded();
  questionInput.focus();
});

checkApi();