import { HTTP_ORIGIN } from './config'

export interface LoginCryptoParams {
  algorithm: string
  login_sid: string
  key_b64: string
}

export async function fetchLoginCryptoParams(): Promise<LoginCryptoParams> {
  const base = HTTP_ORIGIN.replace(/\/$/, '')
  const r = await fetch(`${base}/api/v1/public/login-crypto`)
  if (!r.ok) throw new Error(`login-crypto ${r.status}`)
  return r.json()
}
