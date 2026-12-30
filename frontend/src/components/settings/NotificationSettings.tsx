import { useEffect, useState } from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Field, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { listsApi, type List } from "@/utils/api/lists"
import {
  notificationSettingsApi,
  type CreatedListWebhook,
  type InstanceNotificationSettings,
  type ListWebhook,
  type NotificationPreferences,
  type NotificationSource,
} from "@/utils/api/notification-settings"

function SourceOptions({
  sources,
  selected,
  onChange,
}: {
  sources: NotificationSource[]
  selected: string[]
  onChange: (source: string, enabled: boolean) => void
}) {
  return (
    <div className="grid gap-3">
      {sources.map((source) => (
        <label key={source.id} className="flex items-center gap-3 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-primary"
            checked={selected.includes(source.id)}
            onChange={(event) => onChange(source.id, event.target.checked)}
          />
          {source.label}
        </label>
      ))}
    </div>
  )
}

function updateSelection(current: string[], source: string, enabled: boolean) {
  return enabled
    ? [...new Set([...current, source])]
    : current.filter((value) => value !== source)
}

function AdminNotificationSettings() {
  const { t } = useTranslation()
  const [settings, setSettings] = useState<InstanceNotificationSettings | null>(null)
  const [enabledSources, setEnabledSources] = useState<string[]>([])
  const [subject, setSubject] = useState("")
  const [lists, setLists] = useState<List[]>([])
  const [selectedList, setSelectedList] = useState("")
  const [webhooks, setWebhooks] = useState<ListWebhook[]>([])
  const [webhookUrl, setWebhookUrl] = useState("")
  const [webhookEvents, setWebhookEvents] = useState<string[]>([])
  const [editingWebhook, setEditingWebhook] = useState<string | null>(null)
  const [createdSecret, setCreatedSecret] = useState("")
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")
  const [webhookError, setWebhookError] = useState("")

  useEffect(() => {
    Promise.all([notificationSettingsApi.adminSettings(), listsApi.list()])
      .then(([loadedSettings, loadedLists]) => {
        setSettings(loadedSettings)
        setEnabledSources(loadedSettings.enabled_sources)
        setSubject(loadedSettings.vapid_subject)
        setLists(loadedLists)
        setSelectedList(loadedLists[0]?.uuid ?? "")
      })
      .catch(() => setError(t("settings.notifications.loadError")))
      .finally(() => setLoading(false))
  }, [t])

  useEffect(() => {
    if (!selectedList) {
      return
    }
    notificationSettingsApi.webhooks(selectedList)
      .then(setWebhooks)
      .catch(() => setWebhookError(t("settings.notifications.webhookLoadError")))
  }, [selectedList, t])

  async function saveInstanceSettings() {
    setSaving(true)
    setError("")
    try {
      const updated = await notificationSettingsApi.updateAdminSettings({
        enabled_sources: enabledSources,
        vapid_subject: subject,
      })
      setSettings(updated)
      setEnabledSources(updated.enabled_sources)
      setSubject(updated.vapid_subject)
    } catch {
      setError(t("settings.notifications.saveError"))
    } finally {
      setSaving(false)
    }
  }

  async function generateVapidKeys() {
    setSaving(true)
    setError("")
    try {
      await notificationSettingsApi.updateAdminSettings({ vapid_subject: subject })
      await notificationSettingsApi.generateVapidKeys()
      setSettings(await notificationSettingsApi.adminSettings())
    } catch {
      setError(t("settings.notifications.vapidError"))
    } finally {
      setSaving(false)
    }
  }

  function startWebhookEdit(webhook: ListWebhook) {
    setEditingWebhook(webhook.uuid)
    setWebhookUrl(webhook.url)
    setWebhookEvents(webhook.events)
    setWebhookError("")
    setCreatedSecret("")
  }

  function resetWebhookForm() {
    setEditingWebhook(null)
    setWebhookUrl("")
    setWebhookEvents([])
  }

  async function saveWebhook(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedList) return
    setWebhookError("")
    setCreatedSecret("")
    try {
      if (editingWebhook) {
        const updated = await notificationSettingsApi.updateWebhook(selectedList, editingWebhook, {
          url: webhookUrl,
          events: webhookEvents,
        })
        setWebhooks((current) => current.map((webhook) => webhook.uuid === updated.uuid ? updated : webhook))
      } else {
        const created: CreatedListWebhook = await notificationSettingsApi.createWebhook(selectedList, {
          url: webhookUrl,
          events: webhookEvents,
          enabled: true,
        })
        setWebhooks((current) => [...current, created])
        setCreatedSecret(created.secret)
      }
      resetWebhookForm()
    } catch {
      setWebhookError(t("settings.notifications.webhookSaveError"))
    }
  }

  async function toggleWebhook(webhook: ListWebhook) {
    try {
      const updated = await notificationSettingsApi.updateWebhook(selectedList, webhook.uuid, {
        enabled: !webhook.enabled,
      })
      setWebhooks((current) => current.map((item) => item.uuid === updated.uuid ? updated : item))
    } catch {
      setWebhookError(t("settings.notifications.webhookSaveError"))
    }
  }

  async function deleteWebhook(webhook: ListWebhook) {
    if (!window.confirm(t("settings.notifications.webhookDeleteConfirm", { url: webhook.url }))) return
    try {
      await notificationSettingsApi.removeWebhook(selectedList, webhook.uuid)
      setWebhooks((current) => current.filter((item) => item.uuid !== webhook.uuid))
      if (editingWebhook === webhook.uuid) resetWebhookForm()
    } catch {
      setWebhookError(t("settings.notifications.webhookSaveError"))
    }
  }

  if (loading) {
    return <p className="text-sm text-muted-foreground">{t("settings.notifications.loading")}</p>
  }

  return (
    <section className="grid gap-6 border-b pb-7">
      <div>
        <h2 className="font-semibold">{t("settings.notifications.adminTitle")}</h2>
        <p className="text-sm text-muted-foreground">{t("settings.notifications.adminDescription")}</p>
      </div>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <div className="grid gap-4">
        <h3 className="text-sm font-medium">{t("settings.notifications.instanceSources")}</h3>
        <SourceOptions
          sources={settings?.available_sources ?? []}
          selected={enabledSources}
          onChange={(source, enabled) => setEnabledSources((current) => updateSelection(current, source, enabled))}
        />
      </div>
      <Field>
        <FieldLabel htmlFor="vapid-subject">{t("settings.notifications.vapidSubject")}</FieldLabel>
        <Input id="vapid-subject" value={subject} onChange={(event) => setSubject(event.target.value)} />
      </Field>
      <div className="flex flex-wrap gap-2">
        <Button type="button" onClick={() => void saveInstanceSettings()} disabled={saving}>
          {t("settings.notifications.saveSettings")}
        </Button>
        <Button type="button" variant="outline" onClick={() => void generateVapidKeys()} disabled={saving}>
          {settings?.vapid_configured
            ? t("settings.notifications.rotateVapid")
            : t("settings.notifications.generateVapid")}
        </Button>
      </div>

      <div className="grid gap-4 border-t pt-5">
        <div>
          <h3 className="font-medium">{t("settings.notifications.webhooksTitle")}</h3>
          <p className="text-sm text-muted-foreground">{t("settings.notifications.webhooksDescription")}</p>
        </div>
        {lists.length > 0 ? (
          <Field>
            <FieldLabel htmlFor="webhook-list">{t("settings.notifications.chooseList")}</FieldLabel>
            <select
              id="webhook-list"
              className="h-10 rounded-md border bg-background px-3 text-sm"
              value={selectedList}
              onChange={(event) => {
                setSelectedList(event.target.value)
                resetWebhookForm()
                setCreatedSecret("")
              }}
            >
              {lists.map((list) => <option key={list.uuid} value={list.uuid}>{list.name}</option>)}
            </select>
          </Field>
        ) : (
          <p className="text-sm text-muted-foreground">{t("settings.notifications.noLists")}</p>
        )}
        {selectedList && (
          <>
            <form onSubmit={(event) => void saveWebhook(event)} className="grid gap-4 rounded-lg border p-4">
              <Field>
                <FieldLabel htmlFor="webhook-url">{t("settings.notifications.webhookUrl")}</FieldLabel>
                <Input
                  id="webhook-url"
                  type="url"
                  required
                  value={webhookUrl}
                  onChange={(event) => setWebhookUrl(event.target.value)}
                  placeholder="https://example.com/webhook"
                />
              </Field>
              <SourceOptions
                sources={(settings?.available_sources ?? []).filter((source) => enabledSources.includes(source.id))}
                selected={webhookEvents}
                onChange={(source, enabled) => setWebhookEvents((current) => updateSelection(current, source, enabled))}
              />
              <div className="flex gap-2">
                <Button type="submit">{editingWebhook
                  ? t("settings.notifications.saveWebhook")
                  : t("settings.notifications.addWebhook")}</Button>
                {editingWebhook && (
                  <Button type="button" variant="outline" onClick={resetWebhookForm}>
                    {t("settings.admin.cancel")}
                  </Button>
                )}
              </div>
            </form>
            {webhookError && <p role="alert" className="text-sm text-destructive">{webhookError}</p>}
            {createdSecret && (
              <div className="rounded-lg border border-primary/30 bg-primary/5 p-4">
                <p className="text-sm font-medium">{t("settings.notifications.webhookSecretOnce")}</p>
                <code className="mt-2 block break-all text-xs">{createdSecret}</code>
              </div>
            )}
            <div className="grid gap-3">
              {webhooks.map((webhook) => (
                <article key={webhook.uuid} className="grid gap-3 rounded-lg border p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="break-all text-sm font-medium">{webhook.url}</p>
                    <span className="text-xs text-muted-foreground">
                      {webhook.enabled ? t("settings.notifications.enabled") : t("settings.notifications.disabled")}
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {webhook.events.map((source) => settings?.available_sources.find((item) => item.id === source)?.label ?? source).join(", ")}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Button type="button" size="sm" variant="outline" onClick={() => startWebhookEdit(webhook)}>
                      {t("settings.notifications.editWebhook")}
                    </Button>
                    <Button type="button" size="sm" variant="outline" onClick={() => void toggleWebhook(webhook)}>
                      {webhook.enabled
                        ? t("settings.notifications.disableWebhook")
                        : t("settings.notifications.enableWebhook")}
                    </Button>
                    <Button type="button" size="sm" variant="destructive" onClick={() => void deleteWebhook(webhook)}>
                      {t("settings.notifications.deleteWebhook")}
                    </Button>
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </div>
    </section>
  )
}

function urlBase64ToUint8Array(value: string) {
  const padding = "=".repeat((4 - value.length % 4) % 4)
  const base64 = (value + padding).replace(/-/g, "+").replace(/_/g, "/")
  const raw = window.atob(base64)
  return Uint8Array.from(raw, (character) => character.charCodeAt(0))
}

function UserNotificationSettings() {
  const { t } = useTranslation()
  const [preferences, setPreferences] = useState<NotificationPreferences | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")

  useEffect(() => {
    notificationSettingsApi.preferences()
      .then(setPreferences)
      .catch(() => setError(t("settings.notifications.loadError")))
  }, [t])

  async function saveSources(next: string[]) {
    if (!preferences) return
    setSaving(true)
    setError("")
    try {
      setPreferences(await notificationSettingsApi.updatePreferences({ enabled_sources: next }))
    } catch {
      setError(t("settings.notifications.saveError"))
    } finally {
      setSaving(false)
    }
  }

  async function togglePush(enabled: boolean) {
    if (!preferences) return
    setSaving(true)
    setError("")
    try {
      if (enabled) {
        if (
          !preferences.push_configured
          || !("serviceWorker" in navigator)
          || !("PushManager" in window)
          || !("Notification" in window)
        ) {
          throw new Error(t("settings.notifications.pushUnavailable"))
        }
        const permission = await window.Notification.requestPermission()
        if (permission !== "granted") {
          throw new Error(t("settings.notifications.permissionDenied"))
        }
        const config = await notificationSettingsApi.pushConfig()
        const registration = await navigator.serviceWorker.ready
        let subscription = await registration.pushManager.getSubscription()
        if (!subscription) {
          subscription = await registration.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: urlBase64ToUint8Array(config.public_key),
          })
        }
        const serialized = subscription.toJSON()
        const p256dh = serialized.keys?.p256dh
        const auth = serialized.keys?.auth
        if (!serialized.endpoint || !p256dh || !auth) {
          throw new Error(t("settings.notifications.subscriptionError"))
        }
        await notificationSettingsApi.addSubscription({
          endpoint: serialized.endpoint,
          p256dh,
          auth,
        })
        setPreferences(await notificationSettingsApi.updatePreferences({ push_enabled: true }))
      } else {
        const subscriptions = await notificationSettingsApi.subscriptions()
        await notificationSettingsApi.updatePreferences({ push_enabled: false })
        const registration = await navigator.serviceWorker?.getRegistration()
        await registration?.pushManager.getSubscription().then((subscription) => subscription?.unsubscribe())
        await Promise.all(subscriptions.map((subscription) => notificationSettingsApi.removeSubscription(subscription.uuid)))
        setPreferences(await notificationSettingsApi.preferences())
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : t("settings.notifications.saveError"))
      try {
        setPreferences(await notificationSettingsApi.preferences())
      } catch {
        setError(t("settings.notifications.saveError"))
      }
    } finally {
      setSaving(false)
    }
  }

  if (!preferences) {
    return (
      <section className="border-b pb-7">
        {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : (
          <p className="text-sm text-muted-foreground">{t("settings.notifications.loading")}</p>
        )}
      </section>
    )
  }

  return (
    <section className="grid gap-4 border-b pb-7">
      <div>
        <h2 className="font-semibold">{t("settings.notifications.userTitle")}</h2>
        <p className="text-sm text-muted-foreground">{t("settings.notifications.userDescription")}</p>
      </div>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <SourceOptions
        sources={preferences.available_sources}
        selected={preferences.enabled_sources}
        onChange={(source, enabled) => {
          const next = updateSelection(preferences.enabled_sources, source, enabled)
          void saveSources(next)
        }}
      />
      <Field>
        <FieldLabel className="flex-row items-center gap-3 text-sm font-normal">
          <Switch
            checked={preferences.push_enabled}
            disabled={saving || !preferences.push_configured}
            onCheckedChange={(checked) => void togglePush(checked)}
          />
          {t("settings.notifications.pushLabel")}
        </FieldLabel>
      </Field>
      {!preferences.push_configured && (
        <p className="text-sm text-muted-foreground">{t("settings.notifications.pushNotConfigured")}</p>
      )}
    </section>
  )
}

export function AdminNotificationSettingsPanel() {
  return <AdminNotificationSettings />
}

export function UserNotificationSettingsPanel() {
  return <UserNotificationSettings />
}
