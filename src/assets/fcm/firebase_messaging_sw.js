importScripts(
  "https://www.gstatic.com/firebasejs/11.10.0/firebase-app-compat.js",
);
importScripts(
  "https://www.gstatic.com/firebasejs/11.10.0/firebase-messaging-compat.js",
);

const serializedConfig = new URL(self.location.href).searchParams.get(
  "firebaseConfig",
);
if (!serializedConfig) {
  throw new Error("Firebase Messaging worker is missing its public config.");
}

firebase.initializeApp(JSON.parse(serializedConfig));
const messaging = firebase.messaging();

messaging.onBackgroundMessage((payload) => {
  const data = payload.data || {};
  const title = data.title || "Doçura de Esperança";
  const options = {
    body: data.body || "",
    data: { url: data.url || "/" },
  };
  return self.registration.showNotification(title, options);
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(
    (async () => {
      let destination = new URL(
        event.notification.data?.url || "/",
        self.location.origin,
      );
      if (destination.origin !== self.location.origin) {
        destination = new URL("/", self.location.origin);
      }

      const windows = await self.clients.matchAll({
        type: "window",
        includeUncontrolled: true,
      });
      for (const client of windows) {
        if (client.url.startsWith(self.location.origin)) {
          await client.focus();
          if (client.navigate) {
            await client.navigate(destination.href);
          }
          return;
        }
      }
      await self.clients.openWindow(destination.href);
    })(),
  );
});
