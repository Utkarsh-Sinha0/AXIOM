const getEnvValue = (key: 'VITE_API_URL' | 'VITE_WS_URL'): string | undefined => {
  if (typeof import.meta !== 'undefined' && import.meta.env) {
    return import.meta.env[key]
  }
  return undefined
}

export const getApiBaseUrl = (): string => {
  return getEnvValue('VITE_API_URL') ?? window.location.origin
}

export const getWsBaseUrl = (): string => {
  return getEnvValue('VITE_WS_URL') ?? getApiBaseUrl()
}

export const buildApiUrl = (path: string): string => {
  return new URL(path, getApiBaseUrl()).toString()
}

export const buildWsUrl = (path: string): string => {
  const base = getWsBaseUrl()
  const wsBase = base.startsWith('https://')
    ? base.replace('https://', 'wss://')
    : base.startsWith('http://')
      ? base.replace('http://', 'ws://')
      : base
  return new URL(path, wsBase).toString()
}
