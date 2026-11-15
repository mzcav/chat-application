"use strict";

// temporary URL
// CHANGED: support local network connections from multiple devices
const SERVER_BASE_URL = `ws://${window.location.hostname}:8000`;

// SRS 2.1.1 and 2.1.2 limits
// SDD 4.1 constants in class diagram
const MIN_USERNAME_LENGTH = 3;
const MAX_USERNAME_LENGTH = 16;
const USERNAME_PATTERN = /^[A-Za-z0-9_-]+$/;
const MAX_MESSAGE_LENGTH = 500;

const ERRORS = {
  username_invalid_length: { // SRS 2.1.8.1.1
    target: "username",
    text: `Usernames must be ${MIN_USERNAME_LENGTH} to ${MAX_USERNAME_LENGTH} characters.`,
  },
  username_invalid_chars: { // SRS 2.1.8.1.2
    target: "username",
    text: "Usernames can only contain letters, digits, underscores, and dashes.",
  },
  username_taken: { // SRS 2.1.8.1.3
    target: "username",
    text: "That username is already in use. Choose a different one.",
  },
  message_empty: {
    target: "message", // SRS 2.1.8.2.1
    text: "Your message can't be empty."
  },
  message_too_long: { // SRS 2.1.8.2.2
    target: "message",
    text: `Your message is too long. Messages can be up to ${MAX_MESSAGE_LENGTH} characters.`,
  },
  message_rate_limited: {
    target: "message",
    text: "You are sending messages too quickly. Please wait a moment and try again.",
  }
};
const FALLBACK_ERROR_TEXT = "Something went wrong. Please try again.";
const CONNECTION_LOST_TEXT = "Connection lost. You have left the chat."; // SRS 2.1.8.3
const CONNECTION_FAILED_TEXT = "Could not connect to the chat. Please try again.";

const connectionError = document.getElementById("connection-error");
const joinView = document.getElementById("join-view");
const joinForm = document.getElementById("join-form");
const usernameInput = document.getElementById("username");
const usernameError = document.getElementById("username-error");
const joinButton = joinForm.querySelector("button[type='submit']");
 
const chatView = document.getElementById("chat-view");
const messagesEl = document.getElementById("messages");
const userListEl = document.getElementById("user-list");
const userCountEl = document.getElementById("user-count");
const messageForm = document.getElementById("message-form");
const messageInput = document.getElementById("message-input");
const messageError = document.getElementById("message-error");
const leaveButton = document.getElementById("leave-button");

let currentUsername = null;
let inChat = false;

let joinRejected = false;

function showView(name) {
  joinView.hidden = name !== "join";
  chatView.hidden = name !== "chat";
}

function showError(box, text, input) {
  box.textContent = text;
  box.hidden = false;
  if (input) input.setAttribute("aria-invalid", "true");
}

function clearError(box, input) {
  box.textContent = "";
  box.hidden = true;
  if (input) input.removeAttribute("aria-invalid");
}

function showCodedError(code) {
  const error = ERRORS[code];
  if (!error) {
    showError(connectionError, FALLBACK_ERROR_TEXT);
  } else if (error.target === "username") {
    showError(usernameError, error.text, usernameInput);
  } else {
    showError(messageError, error.text, messageInput);
  }
}

function addToFeed(element) {
  messagesEl.appendChild(element);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

// SRS 2.1.4
// SRS 2.3.4.1 textContent can only be plain text
function addMessage(username, text) {
  const row = document.createElement("div");
  row.className = "message";

  const who = document.createElement("span");
  who.className = "who";
  who.textContent = username;

  const body = document.createElement("span");
  body.className = "text";
  body.textContent = text;

  row.append(who, ": ", body);
  addToFeed(row);
}

// SRS 2.15, 2.1.7 join and leave notifications
// SRS 2.1.9.1 notification confirming connection
function addNotice(text, isConfirmation = false) {
  const notice = document.createElement("div");
  notice.className = isConfirmation ? "notice ok" : "notice";
  notice.textContent = text;
  addToFeed(notice);
}

// SRS 2.1.6, 2.2.3 update user list and user count
function setUserList(users) {
  userListEl.replaceChildren();
  for (const name of users) {
    const item = document.createElement("li");
    if (name === currentUsername) {
      item.className = "me";
      item.textContent = `${name} (you)`;
    } else {
      item.textContent = name;
    }
    userListEl.appendChild(item);
  }
  userCountEl.textContent = users.length;
}

// SRS 2.3.3.4 refresh chat screen, no persistent storage
function resetChatView() {
  messagesEl.replaceChildren();
  userListEl.replaceChildren();
  userCountEl.textContent = "0";
  messageInput.value = "";
  clearError(messageError, messageInput);
  setPickerOpen(false);
}

function returnToJoinScreen(bannerText) {
  inChat = false;
  currentUsername = null;
  resetChatView();
  setJoining(false);
  showView("join");
  if (bannerText) showError(connectionError, bannerText);
  usernameInput.focus();
}

function setJoining(isJoining) {
  joinButton.disabled = isJoining;
}

function handleServerEvent(event) {
  switch (event.type) {
    case "joined": // SRS 2.2.1 server accepted join request
      inChat = true;
      currentUsername = event.username;
      setJoining(false);
      resetChatView();
      showView("chat");
      addNotice(`You joined the chat as ${event.username}.`, true);
      setUserList(event.users);
      messageInput.focus();
      break;

    case "user_joined":
      addNotice(`${event.username} joined the chat`);
      setUserList(event.users);
      break;

    case "user_left":
      addNotice(`${event.username} left the chat`);
      setUserList(event.users);
      break;

    case "message":
      addMessage(event.username, event.text);
      break;

    case "error":
      setJoining(false);
      if (!inChat) joinRejected = true;
      showCodedError(event.code);
      break;

    case "connection_lost":
      if (!inChat && joinRejected) {
        joinRejected = false;
        break;
      }
      returnToJoinScreen(inChat ? CONNECTION_LOST_TEXT : CONNECTION_FAILED_TEXT);
      break;
  }
}

function checkUsername(name) {
  if (name.length < MIN_USERNAME_LENGTH || name.length > MAX_USERNAME_LENGTH) {
    return "username_invalid_length";
  }
  if (!USERNAME_PATTERN.test(name)) return "username_invalid_chars";
  return null;
}

function checkMessage(text) {
  if (text.trim() === "") return "message_empty";
  if (text.length > MAX_MESSAGE_LENGTH) return "message_too_long";
  return null;
}

// SRS 2.1,1, 2.2.1.1 join request
joinForm.addEventListener("submit", (event) => {
  event.preventDefault();
  clearError(connectionError);
  clearError(usernameError, usernameInput);
  joinRejected = false;

  const username = usernameInput.value;
  const problem = checkUsername(username);
  if (problem) {
    showCodedError(problem);
    return;
  }

  setJoining(true);
  connection.join(username);
});

// SRS 2.1.2, 2.2.2.1 Send a message
messageForm.addEventListener("submit", (event) => {
  event.preventDefault();
  clearError(messageError, messageInput);

  const text = messageInput.value;
  const problem = checkMessage(text);
  if (problem) {
    showCodedError(problem);
    return;
  }

  connection.sendMessage(text);
  messageInput.value = "";
  setPickerOpen(false);
  messageInput.focus();
});

// SRS 2.1.3, 2.2.4.1 Leave request
leaveButton.addEventListener("click", () => {
  connection.leave();
  returnToJoinScreen();
});

usernameInput.addEventListener("input", () => clearError(usernameError, usernameInput));
messageInput.addEventListener("input", () => clearError(messageError, messageInput));

// Emoji picker next to the send button
const emojiButton = document.getElementById("emoji-button");
const emojiPicker = document.getElementById("emoji-picker");

const EMOJIS = [
  "😀", "😂", "🤣", "😊", "😍", "😎",
  "🤔", "😅", "😭", "😡", "😴", "🙄",
  "👍", "👎", "👏", "🙏", "👋", "🤝",
  "🔥", "💯", "🎉", "❤️", "👀", "✅",
];

function setPickerOpen(open) {
  emojiPicker.hidden = !open;
  emojiButton.setAttribute("aria-expanded", open);
}

function insertEmoji(emoji) {
  const start = messageInput.selectionStart ?? messageInput.value.length;
  const end = messageInput.selectionEnd ?? messageInput.value.length;
  messageInput.value = messageInput.value.slice(0, start) + emoji + messageInput.value.slice(end);
  const cursor = start + emoji.length;
  messageInput.focus();
  messageInput.setSelectionRange(cursor, cursor);
  clearError(messageError, messageInput);
}

for (const emoji of EMOJIS) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = emoji;
  button.addEventListener("click", () => insertEmoji(emoji));
  emojiPicker.appendChild(button);
}

emojiButton.addEventListener("click", () => setPickerOpen(emojiPicker.hidden));

document.addEventListener("click", (event) => {
  if (!emojiPicker.hidden && !emojiPicker.contains(event.target) && !emojiButton.contains(event.target)) {
    setPickerOpen(false);
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !emojiPicker.hidden) {
    setPickerOpen(false);
    emojiButton.focus();
  }
});

// SDD 3.1.1 Client Connection
function createWebSocketConnection(onEvent) {
  let socket = null;

  return {
    join(username) {
      const thisSocket = new WebSocket(`${SERVER_BASE_URL}/${encodeURIComponent(username)}`);
      socket = thisSocket;

      thisSocket.addEventListener("message", (event) => {
        let data;
        try {
          data = JSON.parse(event.data);
        } catch {
          return;
        }
        onEvent(data);
      });

      thisSocket.addEventListener("close", () => {
        if (socket === thisSocket) {
          socket = null;
          onEvent({ type: "connection_lost" });
        }
      });
    },

    sendMessage(text) {
      if (socket && socket.readyState === WebSocket.OPEN) socket.send(text);
    },

    leave() {
      const thisSocket = socket;
      socket = null;
      if (thisSocket) thisSocket.close();
    },
  };
}

const connection = createWebSocketConnection(handleServerEvent);

// Dark mode, saved so it stays the same next time
const themeToggle = document.getElementById("theme-toggle");

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  themeToggle.textContent = theme === "dark" ? "☀️ Light mode" : "🌙 Dark mode";
}

function getStartingTheme() {
  let saved = null;
  try {
    saved = localStorage.getItem("theme");
  } catch {
    // storage can be blocked, just use the default
  }
  if (saved === "dark" || saved === "light") return saved;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

themeToggle.addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(next);
  try {
    localStorage.setItem("theme", next);
  } catch {}
});

applyTheme(getStartingTheme());

showView("join");
usernameInput.focus();