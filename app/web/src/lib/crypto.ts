// Passphrase-encrypted key bundles for import/export (AES-GCM, PBKDF2-SHA256 250k iterations). Browser-only.

const enc = new TextEncoder();
const dec = new TextDecoder();

async function deriveKey(passphrase: string, salt: Uint8Array): Promise<CryptoKey> {
  const base = await crypto.subtle.importKey("raw", enc.encode(passphrase), "PBKDF2", false, ["deriveKey"]);
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", salt, iterations: 250_000, hash: "SHA-256" },
    base,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"],
  );
}

const b64 = (b: ArrayBuffer | Uint8Array) => btoa(String.fromCharCode(...new Uint8Array(b)));
const unb64 = (s: string) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

export async function encryptBundle(data: object, passphrase: string): Promise<string> {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await deriveKey(passphrase, salt);
  const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, enc.encode(JSON.stringify(data)));
  return JSON.stringify({ kbos_keys: 1, alg: "AES-GCM/PBKDF2-SHA256-250k", salt: b64(salt), iv: b64(iv), data: b64(ct) }, null, 2);
}

export async function decryptBundle(text: string, passphrase: string): Promise<Record<string, string>> {
  const obj = JSON.parse(text);
  if (!obj.kbos_keys) throw new Error("Not a KBOS key bundle");
  const key = await deriveKey(passphrase, unb64(obj.salt));
  try {
    const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: unb64(obj.iv) }, key, unb64(obj.data));
    return JSON.parse(dec.decode(pt));
  } catch {
    throw new Error("Wrong passphrase or damaged file");
  }
}
