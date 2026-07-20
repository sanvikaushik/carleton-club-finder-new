import { api } from "../shared/api/http";
import type { ScheduleResponse } from "./types";

export async function getSchedule(): Promise<ScheduleResponse> {
  const res = await api.get("/schedule");
  return res.data;
}
