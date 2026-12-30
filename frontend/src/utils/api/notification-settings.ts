import { deleteData, fetchData, patchData, postData } from "./base"

export type NotificationSource = {
  id: string
  label: string
}

export type NotificationPreferences = {
  enabled_sources: string[]
  available_sources: NotificationSource[]
  push_enabled: boolean
  push_configured: boolean
}

export type InstanceNotificationSettings = {
  enabled_sources: string[]
  available_sources: NotificationSource[]
  vapid_configured: boolean
  vapid_public_key: string
  vapid_subject: string
}

export type ListWebhook = {
  uuid: string
  url: string
  events: string[]
  enabled: boolean
  created_at: string
}

export type CreatedListWebhook = ListWebhook & { secret: string }

export type PushSubscriptionRecord = {
  uuid: string
  endpoint: string
  created_at: string
}

export const notificationSettingsApi = {
  preferences: () => fetchData<NotificationPreferences>("/api/notifications/preferences/"),
  updatePreferences: (payload: Partial<Pick<NotificationPreferences, "enabled_sources" | "push_enabled">>) =>
    patchData<NotificationPreferences>("/api/notifications/preferences/", payload),
  pushConfig: () => fetchData<{ public_key: string; configured: boolean }>("/api/notifications/push-config/"),
  subscriptions: () => fetchData<PushSubscriptionRecord[]>("/api/notifications/push-subscriptions/"),
  addSubscription: (payload: { endpoint: string; p256dh: string; auth: string }) =>
    postData<PushSubscriptionRecord>("/api/notifications/push-subscriptions/", payload),
  removeSubscription: (uuid: string) =>
    deleteData<void>(`/api/notifications/push-subscriptions/${uuid}/`),
  adminSettings: () => fetchData<InstanceNotificationSettings>("/api/notifications/admin-settings/"),
  updateAdminSettings: (payload: Partial<Pick<InstanceNotificationSettings, "enabled_sources" | "vapid_subject">>) =>
    patchData<InstanceNotificationSettings>("/api/notifications/admin-settings/", payload),
  generateVapidKeys: () =>
    postData<{ configured: boolean; public_key: string }>("/api/notifications/admin-settings/vapid/"),
  webhooks: (listUuid: string) =>
    fetchData<ListWebhook[]>(`/api/admin/lists/${listUuid}/webhooks/`),
  createWebhook: (listUuid: string, payload: Pick<ListWebhook, "url" | "events" | "enabled">) =>
    postData<CreatedListWebhook>(`/api/admin/lists/${listUuid}/webhooks/`, payload),
  updateWebhook: (listUuid: string, webhookUuid: string, payload: Partial<Pick<ListWebhook, "url" | "events" | "enabled">>) =>
    patchData<ListWebhook>(`/api/admin/lists/${listUuid}/webhooks/${webhookUuid}/`, payload),
  removeWebhook: (listUuid: string, webhookUuid: string) =>
    deleteData<void>(`/api/admin/lists/${listUuid}/webhooks/${webhookUuid}/`),
}
