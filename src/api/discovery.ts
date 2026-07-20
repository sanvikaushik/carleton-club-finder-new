import { api } from "../shared/api/http";
import type { DiscoveryPayload } from "./types";

export async function getDiscovery(): Promise<DiscoveryPayload> {
  const res = await api.get("/discover");
  return res.data;
}
