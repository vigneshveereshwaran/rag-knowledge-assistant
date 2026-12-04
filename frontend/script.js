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

const uploadedFiles = new Set();

/* ---------- API status ---------- */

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

/* ---------- Safe text and Markdown rendering ---------- */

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

function renderMarkdown(text) {
  let html = escapeHtml(text);

  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  html = html.replace(/\n/g, "<br>");

  return html;
}

/* ---------- Chat messages ---------- */

function showWelcomeIfNeeded() {
  if (welcome) {
    welcome.style.display =
      chatMessages.children.length > 0 ? "none" : "block";
  }
}

function getSourceLabel(source, index) {
  const sourceId =
    source.source_id ??
    source.source_number ??
    source.id ??
    source.number;

  if (sourceId !== undefined && sourceId !== null) {
    const idText = String(sourceId);

    return idText.startsWith("Source ")
      ? idText
      : `Source ${idText}`;
  }

  return `Source ${index + 1}`;
}

function getSourceFilename(source) {
  return (
    source.filename ??
    source.file_name ??
    source.source ??
    source.document ??
    source.name ??
    "Document"
  );
}

function getSourcePage(source) {
  return (
    source.page ??
    source.page_number ??
    source.page_no ??
    null
  );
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

      if (typeof source === "string") {
        item.textContent = `${index + 1}. ${source}`;
      } else if (source && typeof source === "object") {
        const label = getSourceLabel(source, index);
        const filename = getSourceFilename(source);
        const page = getSourcePage(source);

        item.textContent =
          page !== null && page !== undefined && page !== ""
            ? `${label}: ${filename} — page ${page}`
            : `${label}: ${filename}`;
      } else {
        item.textContent = `${index + 1}. ${String(source)}`;
      }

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

/* ---------- Document list ---------- */

function renderDocument(filename) {
  if (uploadedFiles.has(filename)) {
    return;
  }

  uploadedFiles.add(filename);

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

/* ---------- Upload document ---------- */

uploadButton.addEventListener("click", () => {
  fileInput.click();
});

fileInput.addEventListener("change", async () => {
  const file = fileInput.files[0];

  if (!file) {
    return;
  }

  const allowedExtensions = [".pdf", ".docx", ".txt"];
  const isValidFile = allowedExtensions.some((extension) =>
    file.name.toLowerCase().endsWith(extension)
  );

  if (!isValidFile) {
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

/* ---------- Ask a question ---------- */

questionForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const question = questionInput.value.trim();

  if (!question) {
    return;
  }

  addMessage("user", question);

  questionInput.value = "";
  questionInput.style.height = "auto";
  sendButton.disabled = true;

  const typingMessage = addMessage("assistant", "Searching your documents…");
  typingMessage
    .querySelector(".message-bubble")
    .classList.add("typing");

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

    const sources = Array.isArray(result.sources)
      ? result.sources
      : [];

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

/* ---------- Text area behavior ---------- */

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

/* ---------- Suggested questions ---------- */

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => {
    questionInput.value = button.textContent.trim();
    questionInput.focus();
  });
});

/* ---------- New chat ---------- */

newChatButton.addEventListener("click", () => {
  chatMessages.innerHTML = "";
  questionInput.value = "";
  questionInput.style.height = "auto";

  showWelcomeIfNeeded();
  questionInput.focus();
});

/* ---------- Start ---------- */

checkApi();