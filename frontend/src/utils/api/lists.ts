import { deleteData, fetchData, patchData, postData } from "./base"

export type List = {
  uuid: string
  name: string
  description: string
  item_count: number
  created_at: string
  updated_at: string
}

export type ListItem = {
  uuid: string
  title: string
  url: string
  description: string
  notes: string
  image_url: string
  price: string | null
  currency: string
  in_stock: boolean | null
  priority: 1 | 2 | 3
  status: "wanted" | "acquired" | "archived"
  created_at: string
  updated_at: string
}

export type ListItemHistory = {
  price: string | null
  currency: string
  in_stock: boolean | null
  recorded_at: string
}

export type ProductSearchResult = {
  name: string
  price: number
  currency: string
  url: string
  image_url: string | null
  description: string | null
  in_stock: boolean | null
}

export const listsApi = {
  list: () => fetchData<List[]>("/api/lists/"),
  create: (payload: Pick<List, "name" | "description">) => postData<List>("/api/lists/", payload),
  get: (uuid: string) => fetchData<List & { items: ListItem[] }>(`/api/lists/${uuid}/`),
  update: (uuid: string, payload: Partial<Pick<List, "name" | "description">>) => patchData<List>(`/api/lists/${uuid}/`, payload),
  remove: (uuid: string) => deleteData(`/api/lists/${uuid}/`),
  addItem: (uuid: string, payload: { url: string; priority?: ListItem["priority"] }) => postData<ListItem>(`/api/lists/${uuid}/items/`, payload),
  getItem: (listUuid: string, itemUuid: string) => fetchData<ListItem>(`/api/lists/${listUuid}/items/${itemUuid}/`),
  updateItem: (listUuid: string, itemUuid: string, payload: Partial<ListItem>) => patchData<ListItem>(`/api/lists/${listUuid}/items/${itemUuid}/`, payload),
  removeItem: (listUuid: string, itemUuid: string) => deleteData(`/api/lists/${listUuid}/items/${itemUuid}/`),
  history: (listUuid: string, itemUuid: string) => fetchData<ListItemHistory[]>(`/api/lists/${listUuid}/items/${itemUuid}/history/`),
  searchProducts: (query: string) => postData<{ products: ProductSearchResult[] }>("/api/products/search/", { query }),
}
