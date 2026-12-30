
import { fetchData } from "./base"
export type ListSummary = {
	uuid: string
	name: string
	description: string
	item_count: number
	created_at: string
	updated_at: string
}

export type SidebarData = {
	user: { name: string }
	lists: ListSummary[]
	version: string
}

export function getSidebarData() {
	return fetchData<SidebarData>("/api/sidebar/")
}
