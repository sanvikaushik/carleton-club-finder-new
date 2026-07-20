import { api } from "../shared/api/http";
import type { SearchResponse } from "./types";

export async function globalSearch(query: string): Promise<SearchResponse> {
  const res = await api.get("/search", { params: { q: query } });
  return res.data;
}
