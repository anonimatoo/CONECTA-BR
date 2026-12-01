export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const result = await fetch('/api/' + path, {
    method,
    headers: body === undefined ? {} : {'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await result.json().catch(() => ({}))
  if (!result.ok) {
    throw new ApiError(result.status, typeof data.detail === 'string' ? data.detail : 'Confira os dados e tente novamente.')
  }
  return data as T
}

export type Account = {username: string; name: string; plan: string; active: boolean; paid_until: number; theme: string; owner: boolean}
export const message = (error: unknown) => error instanceof Error ? error.message : 'Não foi possível concluir a operação.'
