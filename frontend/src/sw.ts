/// <reference lib="webworker" />

import { clientsClaim } from "workbox-core"
import { cleanupOutdatedCaches, createHandlerBoundToURL, precacheAndRoute } from "workbox-precaching"
import { NavigationRoute, registerRoute } from "workbox-routing"

declare const self: ServiceWorkerGlobalScope & {
  __WB_MANIFEST: Array<{ url: string; revision: string | null }>
}

precacheAndRoute(self.__WB_MANIFEST)
cleanupOutdatedCaches()
clientsClaim()
registerRoute(
  new NavigationRoute(createHandlerBoundToURL("/index.html"), {
    denylist: [/^\/api\//, /^\/media\//],
  }),
)

self.addEventListener("push", (event) => {
  const data = event.data?.json() as { title?: string; body?: string; url?: string } | undefined
  const target = new URL(data?.url || "/app", self.location.origin)
  if (target.origin !== self.location.origin) target.pathname = "/app"
  event.waitUntil(self.registration.showNotification(data?.title || "OpenWishlist", {
    body: data?.body || "",
    icon: "/openwishlist-icon.svg",
    data: { url: `${target.pathname}${target.search}${target.hash}` },
  }))
})

self.addEventListener("notificationclick", (event) => {
  event.notification.close()
  const target = new URL(event.notification.data?.url || "/app", self.location.origin)
  if (target.origin !== self.location.origin) target.pathname = "/app"
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(async (clients) => {
      for (const client of clients) {
        if ("focus" in client) {
          await client.navigate(target.href)
          return client.focus()
        }
      }
      return self.clients.openWindow(target.href)
    }),
  )
})
