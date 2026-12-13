import { apiClient } from '@/api/client'

export interface AdminSummary {
  totalUsers: number
  activeUsers: number
  totalProducts: number
  totalAlerts: number
  activeAlerts: number
  totalSourceWebsites: number
  activeSourceWebsites: number
}

export async function getAdminSummary(): Promise<AdminSummary> {
  const res = await apiClient.get('/admin/summary')
  const attrs = res.data.data.attributes

  return {
    totalUsers: attrs['total-users'],
    activeUsers: attrs['active-users'],
    totalProducts: attrs['total-products'],
    totalAlerts: attrs['total-alerts'],
    activeAlerts: attrs['active-alerts'],
    totalSourceWebsites: attrs['total-source-websites'],
    activeSourceWebsites: attrs['active-source-websites'],
  }
}
