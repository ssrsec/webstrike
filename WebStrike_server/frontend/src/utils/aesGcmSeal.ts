/**
 * 随机 AES-256-GCM 封装：密文格式 Base64( iv_12 || ciphertext+tag )，与 Web Crypto / Python cryptography 一致。
 * 纯 HTTP（无 crypto.subtle）时用 @noble/ciphers。
 */
import { gcm } from '@noble/ciphers/aes'

/** 仅编码该 Uint8Array 视图长度（勿对 subarray 直接用 .buffer，会含多余字节） */
function bytesToB64U8(u8: Uint8Array): string {
  let binary = ''
  const chunk = 0x8000
  for (let i = 0; i < u8.length; i += chunk) {
    binary += String.fromCharCode.apply(
      null,
      Array.from(u8.subarray(i, i + chunk)) as number[],
    )
  }
  return btoa(binary)
}

async function sealWithSubtle(key: Uint8Array, iv: Uint8Array, plain: Uint8Array): Promise<Uint8Array> {
  const keyBuf = key.buffer.slice(key.byteOffset, key.byteOffset + key.byteLength) as ArrayBuffer
  const ck = await crypto.subtle!.importKey('raw', keyBuf, { name: 'AES-GCM', length: 256 }, false, [
    'encrypt',
  ])
  const ct = await crypto.subtle!.encrypt({ name: 'AES-GCM', iv }, ck, plain)
  return new Uint8Array(ct)
}

function sealWithNoble(key: Uint8Array, iv: Uint8Array, plain: Uint8Array): Uint8Array {
  const cipher = gcm(key, iv)
  return cipher.encrypt(plain)
}

/**
 * 用于 Agent 生成器内嵌配置等：随机 32 字节密钥加密一段二进制明文。
 * @returns g — 打包密文 B64；s0/s1 — 密钥两半 B64
 */
export async function aesGcmSealRandomKey(plain: Uint8Array): Promise<{
  g: string
  s0: string
  s1: string
}> {
  const key = crypto.getRandomValues(new Uint8Array(32))
  const iv = crypto.getRandomValues(new Uint8Array(12))

  let ctU8: Uint8Array
  if (typeof crypto !== 'undefined' && crypto.subtle) {
    ctU8 = await sealWithSubtle(key, iv, plain)
  } else {
    ctU8 = sealWithNoble(key, iv, plain)
  }

  const packed = new Uint8Array(iv.length + ctU8.length)
  packed.set(iv, 0)
  packed.set(ctU8, iv.length)

  return {
    g: bytesToB64U8(packed),
    s0: bytesToB64U8(key.subarray(0, 16)),
    s1: bytesToB64U8(key.subarray(16, 32)),
  }
}
