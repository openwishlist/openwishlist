import { useEffect, useState, type FormEvent } from "react"
import { useTranslation } from "react-i18next"
import { Link } from "react-router"
import { Check, ExternalLink, Plus, Search, Trash2 } from "lucide-react"
import BaseScreen from "@/layouts/BaseScreen"
import { Button } from "@/components/ui/button"
import {
  listsApi,
  type List,
  type ListItem,
  type ProductSearchResult,
} from "@/utils/api/lists"

type SelectedList = List & { items: ListItem[] }

export default function Dashboard() {
  const { t } = useTranslation()
  const [lists, setLists] = useState<List[]>([])
  const [selected, setSelected] = useState<SelectedList | null>(null)
  const [newListName, setNewListName] = useState("")
  const [productUrl, setProductUrl] = useState("")
  const [searchQuery, setSearchQuery] = useState("")
  const [searchResults, setSearchResults] = useState<ProductSearchResult[]>([])
  const [loading, setLoading] = useState(true)
  const [working, setWorking] = useState(false)
  const [error, setError] = useState("")

  useEffect(() => {
    let active = true
    async function initializeLists() {
      try {
        const updatedLists = await listsApi.list()
        const firstList = updatedLists[0]
        const initialSelected = firstList ? await listsApi.get(firstList.uuid) : null
        if (!active) return
        setLists(updatedLists)
        setSelected(initialSelected)
      } catch (reason) {
        if (active) setError(reason instanceof Error ? reason.message : t("lists.loadError"))
      } finally {
        if (active) setLoading(false)
      }
    }

    void initializeLists()
    return () => { active = false }
  }, [t])

  async function refreshList(listUuid: string) {
    setSelected(await listsApi.get(listUuid))
    setLists(await listsApi.list())
  }

  async function addItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected || !productUrl.trim()) return
    setWorking(true)
    setError("")
    try {
      await listsApi.addItem(selected.uuid, { url: productUrl.trim() })
      setProductUrl("")
      setSearchResults([])
      await refreshList(selected.uuid)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t("lists.addError"))
    } finally {
      setWorking(false)
    }
  }

  async function searchProducts(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!searchQuery.trim()) return
    setWorking(true)
    setError("")
    try {
      const result = await listsApi.searchProducts(searchQuery.trim())
      setSearchResults(result.products)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t("lists.searchError"))
    } finally {
      setWorking(false)
    }
  }

  async function addSearchResult(product: ProductSearchResult) {
    if (!selected) return
    setWorking(true)
    setError("")
    try {
      await listsApi.addItem(selected.uuid, { url: product.url })
      setSearchResults((current) => current.filter((entry) => entry.url !== product.url))
      await refreshList(selected.uuid)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t("lists.addError"))
    } finally {
      setWorking(false)
    }
  }

  async function createList(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!newListName.trim()) return
    setError("")
    try {
      const list = await listsApi.create({ name: newListName.trim(), description: "" })
      setNewListName("")
      setLists((current) => [...current, list])
      setSelected(await listsApi.get(list.uuid))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t("lists.createError"))
    }
  }

  async function toggleItem(item: ListItem) {
    if (!selected) return
    try {
      await listsApi.updateItem(selected.uuid, item.uuid, { status: item.status === "acquired" ? "wanted" : "acquired" })
      await refreshList(selected.uuid)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t("lists.updateError"))
    }
  }

  async function removeItem(item: ListItem) {
    if (!selected) return
    try {
      await listsApi.removeItem(selected.uuid, item.uuid)
      await refreshList(selected.uuid)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t("lists.removeError"))
    }
  }

  return (
    <BaseScreen title={t("lists.title")} description={t("lists.description")}>
      {error && <p role="alert" className="mb-5 rounded-lg bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
      <div className="grid gap-8 lg:grid-cols-[15rem_1fr]">
        <aside className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">{t("lists.lists")}</h2>
            <span className="text-xs text-muted-foreground">{lists.length}</span>
          </div>
          <div className="space-y-1">
            {lists.map((list) => (
              <button key={list.uuid} type="button" onClick={() => void listsApi.get(list.uuid).then(setSelected)} className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${selected?.uuid === list.uuid ? "bg-primary text-primary-foreground" : "hover:bg-muted"}`}>
                <span className="truncate">{list.name}</span>
                <span className="ml-2 text-xs opacity-70">{list.item_count}</span>
              </button>
            ))}
          </div>
          <form onSubmit={createList} className="flex gap-2 pt-2">
            <input value={newListName} onChange={(event) => setNewListName(event.target.value)} placeholder={t("lists.newList")} aria-label={t("lists.newList")} className="min-w-0 flex-1 rounded-md border bg-background px-2 py-1.5 text-sm" />
            <Button type="submit" size="icon" aria-label={t("lists.createList")}><Plus /></Button>
          </form>
        </aside>

        <section>
          {loading && <p className="text-sm text-muted-foreground">{t("lists.loading")}</p>}
          {!loading && !selected && <div className="rounded-xl border border-dashed p-12 text-center"><h2 className="font-semibold">{t("lists.emptyTitle")}</h2><p className="mt-2 text-sm text-muted-foreground">{t("lists.emptyDescription")}</p></div>}
          {selected && <>
            <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
              <div><p className="text-sm text-muted-foreground">{t("lists.currentList")}</p><h2 className="text-2xl font-semibold">{selected.name}</h2></div>
              <span className="text-sm text-muted-foreground">{t("lists.itemCount", { count: selected.items.length })}</span>
            </div>

            <form onSubmit={addItem} className="mb-3 flex flex-wrap gap-2 rounded-lg border bg-background p-2">
              <input type="url" required value={productUrl} onChange={(event) => setProductUrl(event.target.value)} placeholder={t("lists.productUrl")} aria-label={t("lists.productUrl")} className="min-w-0 flex-1 bg-transparent px-2 text-sm outline-none" />
              <Button type="submit" disabled={working}><Plus /> {working ? t("lists.working") : t("lists.addByLink")}</Button>
            </form>

            <form onSubmit={searchProducts} className="mb-6 flex flex-wrap gap-2 rounded-lg border bg-background p-2">
              <input value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder={t("lists.searchPlaceholder")} aria-label={t("lists.searchPlaceholder")} className="min-w-0 flex-1 bg-transparent px-2 text-sm outline-none" />
              <Button type="submit" variant="outline" disabled={working}><Search /> {t("lists.search")}</Button>
            </form>

            {searchResults.length > 0 && <div className="mb-6 space-y-2">
              <h3 className="text-sm font-semibold">{t("lists.searchResults")}</h3>
              {searchResults.map((product) => <article key={product.url} className="flex items-center gap-3 rounded-lg border p-3">
                {product.image_url && <img src={product.image_url} alt="" className="size-14 rounded object-contain" />}
                <div className="min-w-0 flex-1">
                  <h4 className="truncate text-sm font-medium">{product.name}</h4>
                  <p className="text-sm text-muted-foreground">{product.price} {product.currency}</p>
                </div>
                <a href={product.url} target="_blank" rel="noreferrer" aria-label={t("lists.openProduct", { name: product.name })} className="text-muted-foreground hover:text-foreground"><ExternalLink className="size-4" /></a>
                <Button type="button" size="icon" variant="outline" disabled={working} onClick={() => void addSearchResult(product)} aria-label={t("lists.addProduct", { name: product.name })}><Plus /></Button>
              </article>)}
            </div>}

            <div className="divide-y rounded-xl border">
              {selected.items.map((item) => <article key={item.uuid} className="p-4">
                <div className="flex items-center gap-3">
                  <button type="button" onClick={() => void toggleItem(item)} aria-label={item.status === "acquired" ? t("lists.markWanted") : t("lists.markAcquired")} className={`flex size-7 shrink-0 items-center justify-center rounded-full border ${item.status === "acquired" ? "border-emerald-600 bg-emerald-600 text-white" : "hover:bg-muted"}`}><Check className="size-4" /></button>
                  {item.image_url && <img src={item.image_url} alt="" className="size-12 shrink-0 rounded object-contain" />}
                  <div className="min-w-0 flex-1">
                    <h3 className={`font-medium ${item.status === "acquired" ? "text-muted-foreground line-through" : ""}`}>{item.title}</h3>
                    <p className="text-sm text-muted-foreground">
                      {item.price !== null ? `${item.price} ${item.currency}` : t("lists.priceUnavailable")}
                      {item.in_stock === null ? "" : ` · ${item.in_stock ? t("lists.inStock") : t("lists.outOfStock")}`}
                    </p>
                  </div>
                  {item.url && <a href={item.url} target="_blank" rel="noreferrer" aria-label={t("lists.openProduct", { name: item.title })} className="text-muted-foreground hover:text-foreground"><ExternalLink className="size-4" /></a>}
                  <Link to={`/app/lists/${selected.uuid}/items/${item.uuid}`} className="text-sm text-muted-foreground hover:text-foreground">{t("lists.viewDetails")}</Link>
                  <button type="button" onClick={() => void removeItem(item)} aria-label={t("lists.removeItem", { name: item.title })} className="text-muted-foreground hover:text-destructive"><Trash2 className="size-4" /></button>
                </div>
              </article>)}
              {selected.items.length === 0 && <p className="p-10 text-center text-sm text-muted-foreground">{t("lists.noItems")}</p>}
            </div>
          </>}
        </section>
      </div>
    </BaseScreen>
  )
}
