import { getApps, initializeApp } from "https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js";
import {
  deleteToken,
  getMessaging,
  getToken,
  isSupported,
  onMessage,
} from "https://www.gstatic.com/firebasejs/11.10.0/firebase-messaging.js";

let messaging;
let unsubscribeMessages;

function getFirebaseApp(config) {
  return (
    getApps().find((candidate) => candidate.name === "[DEFAULT]") ??
    initializeApp(config)
  );
}

async function getServiceWorkerRegistration(config) {
  const serviceWorkerUrl = new URL(
    "/firebase_messaging_sw.js",
    window.location.origin,
  );
  serviceWorkerUrl.searchParams.set("firebaseConfig", JSON.stringify(config));
  return navigator.serviceWorker.register(serviceWorkerUrl, { scope: "/fcm/" });
}

async function initializeMessaging(config) {
  if (!(await isSupported())) {
    return false;
  }
  messaging = getMessaging(getFirebaseApp(config));
  return true;
}

export async function requestNotificationToken(config, vapidKey) {
  if (!(await initializeMessaging(config))) {
    return { state: "unsupported", token: "" };
  }

  const permission =
    Notification.permission === "granted"
      ? "granted"
      : await Notification.requestPermission();
  if (permission !== "granted") {
    return { state: permission, token: "" };
  }

  const serviceWorkerRegistration =
    await getServiceWorkerRegistration(config);
  const token = await getToken(messaging, {
    vapidKey,
    serviceWorkerRegistration,
  });
  return { state: token ? "granted" : "unavailable", token: token || "" };
}

export async function getExistingNotificationToken(config, vapidKey) {
  if (!(await initializeMessaging(config))) {
    return { state: "unsupported", token: "" };
  }
  if (Notification.permission !== "granted") {
    return { state: Notification.permission, token: "" };
  }

  const serviceWorkerRegistration =
    await getServiceWorkerRegistration(config);
  const token = await getToken(messaging, {
    vapidKey,
    serviceWorkerRegistration,
  });
  return { state: token ? "granted" : "unavailable", token: token || "" };
}

export async function removeNotificationToken() {
  if (!messaging) {
    return false;
  }
  stopListeningForMessages();
  return deleteToken(messaging);
}

export function listenForMessages(callback) {
  if (!messaging) {
    throw new Error("Firebase Messaging ainda não foi inicializado.");
  }
  if (unsubscribeMessages) {
    return;
  }
  unsubscribeMessages = onMessage(messaging, (payload) => {
    callback(JSON.stringify(payload.data || {}));
  });
}

export function stopListeningForMessages() {
  if (unsubscribeMessages) {
    unsubscribeMessages();
    unsubscribeMessages = undefined;
  }
}
