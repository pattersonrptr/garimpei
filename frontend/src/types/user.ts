/** User domain types */

export interface User {
  id: string
  username: string
  email: string
  isActive: boolean
  isStaff: boolean
  isSuperuser: boolean
  createdAt?: string
  updatedAt?: string
  /** Display name of the user's plan; only the user list carries it. */
  plan?: string
  /** Alerts the user keeps (active or paused); only the user list carries it. */
  alertCount?: number
}
