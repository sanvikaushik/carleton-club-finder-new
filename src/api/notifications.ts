import { api } from "../shared/api/http";
import type { NotificationItem } from "./types";

export async function getNotifications(): Promise<NotificationItem[]> {
  const res = await api.get("/notifications");
  return res.data;
}

export async function getUnreadNotificationCount(): Promise<{ count: number }> {
  const res = await api.get("/notifications/unread-count");
  return res.data;
}

export async function markNotificationRead(notificationId: string): Promise<{
  notification: NotificationItem;
  unreadCount: number;
}> {
  const res = await api.post(`/notifications/${encodeURIComponent(notificationId)}/read`);
  return res.data;
}

export async function markAllNotificationsRead(): Promise<{
  updatedCount: number;
  unreadCount: number;
}> {
  const res = await api.post("/notifications/read-all");
  return res.data;
}

export async function dismissNotification(notificationId: string): Promise<{
  notification: NotificationItem;
  unreadCount: number;
}> {
  const res = await api.post(`/notifications/${encodeURIComponent(notificationId)}/dismiss`);
  return res.data;
}
