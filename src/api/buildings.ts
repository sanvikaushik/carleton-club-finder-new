import { api } from "../shared/api/http";
import type { Building } from "./types";

export async function getBuildings(): Promise<Building[]> {
  const res = await api.get("/buildings");
  return res.data;
}
