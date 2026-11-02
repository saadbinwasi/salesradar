// Salesman: minimal service worker (install ke liye). Cache nahi karta, sab network se aata hai.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
