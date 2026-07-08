/**
 * 登录密码传输：AES-256-GCM，密文格式 Base64( nonce_12 || ciphertext+tag )，与后端 cryptography 一致。
 *
 * 局域网 HTTP（非 localhost）下浏览器无 crypto.subtle，使用 @noble/ciphers 纯 JS 实现。
 */
import { gcm } from '@noble/ciphers/aes'

function bytesToB64(buf: ArrayBuffer): string {
  const bytes = new Uint8Array(buf)
  let binary = ''
  for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]!)
  return btoa(binary)
}

function b64ToBytes(b64: string): Uint8Array {
  const binary = atob(b64)
  const out = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i++) out[i] = binary.charCodeAt(i)
  return out
}

async function encryptWithSubtle(keyRaw: Uint8Array, password: string): Promise<string> {
  const iv = crypto.getRandomValues(new Uint8Array(12))
  const cryptoKey = await crypto.subtle!.importKey(
    'raw',
    keyRaw,
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt'],
  )
  const enc = new TextEncoder().encode(password)
  const ct = await crypto.subtle!.encrypt({ name: 'AES-GCM', iv }, cryptoKey, enc)
  const combined = new Uint8Array(iv.length + ct.byteLength)
  combined.set(iv, 0)
  combined.set(new Uint8Array(ct), iv.length)
  return bytesToB64(combined.buffer)
}

function encryptWithNoble(keyRaw: Uint8Array, password: string): string {
  const nonce = crypto.getRandomValues(new Uint8Array(12))
  const plain = new TextEncoder().encode(password)
  const cipher = gcm(keyRaw, nonce)
  const ct = cipher.encrypt(plain)
  const combined = new Uint8Array(12 + ct.length)
  combined.set(nonce, 0)
  combined.set(ct, 12)
  return bytesToB64(combined.buffer)
}

export async function aesGcmEncryptUtf8Password(keyB64: string, password: string): Promise<string> {
  const keyRaw = b64ToBytes(keyB64)
  if (keyRaw.length !== 32) throw new Error('AES key length invalid')

  if (typeof crypto !== 'undefined' && crypto.subtle) {
    return encryptWithSubtle(keyRaw, password)
  }
  return encryptWithNoble(keyRaw, password)
}
