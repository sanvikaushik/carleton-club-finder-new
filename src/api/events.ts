import { api, buildImageFormData } from "../shared/api/http";
import type { EventPayload, EventModel } from "./types";

export async function getEvents(): Promise<EventModel[]> {
  const res = await api.get("/events");
  return res.data;
}

export async function getFilteredEvents(params: {
  filter?: "now" | "upcoming" | "today" | "myclubs";
  userId?: string;
  scheduleConflicts?: boolean;
  buildingId?: string;
  clubId?: string;
}): Promise<EventModel[]> {
  const res = await api.get("/events", {
    params: {
      filter: params.filter,
      user_id: params.userId,
      schedule_conflicts: params.scheduleConflicts ? "true" : undefined,
      building_id: params.buildingId,
      club_id: params.clubId,
    },
  });
  return res.data;
}

export async function getEvent(id: string): Promise<EventModel> {
  const res = await api.get(`/events/${encodeURIComponent(id)}`);
  return res.data;
}

export async function createClubEvent(clubId: string, payload: EventPayload): Promise<EventModel> {
  const res = await api.post(`/clubs/${encodeURIComponent(clubId)}/events`, payload);
  return res.data;
}

export async function updateClubEvent(eventId: string, payload: EventPayload): Promise<EventModel> {
  const res = await api.put(`/events/${encodeURIComponent(eventId)}`, payload);
  return res.data;
}

export async function cancelClubEvent(eventId: string): Promise<EventModel> {
  const res = await api.delete(`/events/${encodeURIComponent(eventId)}`);
  return res.data;
}

export async function uploadEventImage(eventId: string, file: File): Promise<{ imageUrl: string; event: EventModel }> {
  const res = await api.post(`/events/${encodeURIComponent(eventId)}/image`, buildImageFormData(file));
  return res.data;
}

export async function setEventAttendance(eventId: string, attending: boolean, userId = "u1"): Promise<{
  eventId: string;
  attending: boolean;
  attendanceCount: number;
  attendingEventIds: string[];
}> {
  const res = await api.put(`/events/${encodeURIComponent(eventId)}/attendance`, { userId, attending });
  return res.data;
}
