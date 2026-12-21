export const EXO_CONNECT_DEFAULT_NEXT = '/dashboard'

/**
 * Reads the Flow OS sign-in parameters from a URL fragment such as
 * `#token=<Clerk session token>&next=/workspace/1`.
 */
export function parseExoConnectHash(hash) {
  const params = new URLSearchParams((hash || '').replace(/^#/, ''))
  return { token: params.get('token') || '', next: params.get('next') || '' }
}

/**
 * A same-site path to continue to. Anything that could leave the site, or loop
 * back to the sign-in page, falls back to the dashboard. Mirrors `safe_next` in
 * the backend.
 */
export function safeExoConnectNext(raw) {
  if (
    typeof raw !== 'string' ||
    !raw.startsWith('/') ||
    raw.startsWith('//') ||
    raw.includes('\\') ||
    // eslint-disable-next-line no-control-regex
    /[\u0000-\u001f]/.test(raw)
  ) {
    return EXO_CONNECT_DEFAULT_NEXT
  }
  const path = raw.split(/[?#]/)[0].replace(/\/+$/, '')
  if (path === '/exo/connect') {
    return EXO_CONNECT_DEFAULT_NEXT
  }
  return raw
}

const ERROR_MESSAGES = {
  ERROR_EXO_CONNECT_INVALID_TOKEN: 'exoConnect.invalidToken',
  ERROR_EXO_CONNECT_USER_NOT_ALLOWED: 'exoConnect.notAllowed',
  ERROR_EXO_CONNECT_NO_ACTIVE_USER: 'exoConnect.noActiveUser',
  ERROR_EXO_CONNECT_DISABLED: 'exoConnect.disabled',
}

/** The locale key of the message to show for a failed sign-in request. */
export function exoConnectErrorKey(error) {
  return ERROR_MESSAGES[error?.response?.data?.error] || 'exoConnect.failed'
}
