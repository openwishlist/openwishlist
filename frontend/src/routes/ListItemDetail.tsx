import { useEffect, useState } from "react"
import { useTranslation } from "react-i18next"
import { Link, useParams } from "react-router"
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import BaseScreen from "@/layouts/BaseScreen"
import { listsApi, type ListItem, type ListItemHistory } from "@/utils/api/lists"

export default function ListItemDetail() {
  const { t } = useTranslation()
  const { listUuid, itemUuid } = useParams()
  const [item, setItem] = useState<ListItem | null>(null)
  const [history, setHistory] = useState<ListItemHistory[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    let active = true
    async function loadItem() {
      if (!listUuid || !itemUuid) {
        setError(t("lists.detailLoadError"))
        setLoading(false)
        return
      }
      try {
        const [loadedItem, loadedHistory] = await Promise.all([
          listsApi.getItem(listUuid, itemUuid),
          listsApi.history(listUuid, itemUuid),
        ])
        if (!active) return
        setItem(loadedItem)
        setHistory(loadedHistory)
      } catch (reason) {
        if (active) setError(reason instanceof Error ? reason.message : t("lists.detailLoadError"))
      } finally {
        if (active) setLoading(false)
      }
    }

    void loadItem()
    return () => { active = false }
  }, [itemUuid, listUuid, t])

  const chartData = history
    .filter((entry) => entry.price !== null)
    .map((entry) => ({
      recorded_at: entry.recorded_at,
      price: Number(entry.price),
    }))

  return (
    <BaseScreen title={item?.title ?? t("lists.itemDetails")} description={t("lists.itemDetailsDescription")}>
      <Link to="/app/lists" className="mb-5 inline-flex text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline">
        {t("lists.backToLists")}
      </Link>
      {error && <p role="alert" className="mb-5 rounded-lg bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
      {loading && <p className="text-sm text-muted-foreground">{t("lists.loading")}</p>}
      {!loading && item && <div className="space-y-6">
        <section className="rounded-xl border bg-background p-5">
          <div className="flex flex-col gap-5 sm:flex-row">
            {item.image_url && <img src={item.image_url} alt="" className="max-h-64 w-full rounded-lg object-contain sm:w-56" />}
            <div className="min-w-0 flex-1">
              <h2 className="text-2xl font-semibold">{item.title}</h2>
              <p className="mt-2 text-xl font-medium">
                {item.price === null ? t("lists.priceUnavailable") : `${item.price} ${item.currency}`}
              </p>
              <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
                <div><dt className="text-muted-foreground">{t("lists.availability")}</dt><dd>{item.in_stock === null ? t("lists.unknown") : item.in_stock ? t("lists.inStock") : t("lists.outOfStock")}</dd></div>
                <div><dt className="text-muted-foreground">{t("lists.status")}</dt><dd>{t(`lists.statuses.${item.status}`)}</dd></div>
                <div><dt className="text-muted-foreground">{t("lists.priority")}</dt><dd>{t(`lists.priorities.${item.priority}`)}</dd></div>
                <div><dt className="text-muted-foreground">{t("lists.added")}</dt><dd>{new Date(item.created_at).toLocaleString()}</dd></div>
                <div><dt className="text-muted-foreground">{t("lists.lastUpdated")}</dt><dd>{new Date(item.updated_at).toLocaleString()}</dd></div>
              </dl>
              {item.url && <a href={item.url} target="_blank" rel="noreferrer" className="mt-5 inline-block break-all text-sm text-primary underline">{t("lists.openProduct", { name: item.title })}</a>}
            </div>
          </div>
          <div className="mt-6 grid gap-5 border-t pt-5 md:grid-cols-2">
            <section>
              <h3 className="font-semibold">{t("lists.descriptionLabel")}</h3>
              <p className="mt-2 whitespace-pre-wrap text-sm text-muted-foreground">{item.description || t("lists.noDescription")}</p>
            </section>
            <section>
              <h3 className="font-semibold">{t("lists.notesLabel")}</h3>
              <p className="mt-2 whitespace-pre-wrap text-sm text-muted-foreground">{item.notes || t("lists.noNotes")}</p>
            </section>
          </div>
        </section>

        <section className="rounded-xl border bg-background p-5">
          <h2 className="mb-4 text-lg font-semibold">{t("lists.priceHistory")}</h2>
          {chartData.length === 0 ? <p className="text-sm text-muted-foreground">{t("lists.noPriceHistory")}</p> : (
            <div className="h-72 min-w-0">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 8, right: 12, bottom: 8, left: 12 }}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="recorded_at" tickFormatter={(value: string) => new Date(value).toLocaleDateString()} minTickGap={24} />
                  <YAxis width={80} tickFormatter={(value: number) => `${value} ${item.currency}`} />
                  <Tooltip
                    labelFormatter={(value) => new Date(String(value)).toLocaleString()}
                    formatter={(value) => [`${Number(value).toFixed(2)} ${item.currency}`, t("lists.price")]}
                  />
                  <Line type="monotone" dataKey="price" stroke="var(--primary)" strokeWidth={2} dot={{ r: 3 }} activeDot={{ r: 5 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
      </div>}
    </BaseScreen>
  )
}
