/**
 * Read the JSON:API errors the backend sends. The pages turn the error's
 * `code` and `meta` into a message in the user's language.
 */

export interface ApiErrorObject {
  status?: string
  code?: string
  detail?: string
  meta?: Record<string, unknown>
}

/** The first JSON:API error of an axios-style error, if any. */
export function firstApiError(err: unknown): { status?: number; error?: ApiErrorObject } {
  const response = (err as { response?: { status?: number; data?: { errors?: ApiErrorObject[] } } })
    ?.response
  return { status: response?.status, error: response?.data?.errors?.[0] }
}
