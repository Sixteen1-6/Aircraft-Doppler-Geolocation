// Locks a recording so that only the project's computer can open it, and opens the answer that only this visitor can read.
//
// The locked file passes through a mailbox, and the locked answer lies in a public repository, so nothing readable may be
// in either. The recording, its date and a key made up for this one request (the reply key) are locked with the project's
// public key. The answer comes back locked with the reply key, which is in the visitor's private link and nowhere else.
// visitors/job.py is the other side.

const text = new TextEncoder(), MAGIC = "DOPPLER1", ANSWER = "DOPPLERA";

export const toText = bytes => btoa(Array.from(bytes, b => String.fromCharCode(b)).join("")).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
export const toBytes = t => Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));

export const newReplyKey = () => toText(crypto.getRandomValues(new Uint8Array(32)));

// The name under which the answer is published. It says nothing about the key it is made from.
export async function nameOf(replyKey) {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", text.encode("name:" + replyKey)));
  return Array.from(h.slice(0, 10), b => b.toString(16).padStart(2, "0")).join("");
}

function join(...parts) {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.byteLength, 0));
  let at = 0;
  for (const p of parts) out.set(p instanceof Uint8Array ? p : new Uint8Array(p.buffer ?? p, p.byteOffset ?? 0, p.byteLength), at), at += p.byteLength;
  return out;
}

// 12 bits for each 16-bit sample, or two hours would not fit in the 25 MB that the mailbox takes. Every BLOCK samples share a
// scale, so quiet stretches lose nothing, and what a loud one loses is 72 dB below its loudest sample. A block is its
// scale (0 to 4: how often the samples were halved) and then two samples in every three bytes.
const BLOCK = 256;
const squeezed = n => Math.ceil(n / BLOCK) * (1 + BLOCK * 1.5);

// How many bytes are left for the birds beside so many samples: the mailbox takes 25 MB, and a little goes to the locks.
export const roomBeside = n => 25e6 - 20e3 - squeezed(n);

export function squeeze(samples) {
  const blocks = Math.ceil(samples.length / BLOCK), out = new Uint8Array(squeezed(samples.length));
  for (let b = 0, at = 0; b < blocks; b++) {
    const x = samples.subarray(b * BLOCK, (b + 1) * BLOCK);
    let top = 0, halved = 0;
    for (const v of x) top = Math.max(top, Math.abs(v));
    while (top >> halved > 2048) halved++;
    const small = i => Math.min(4095, Math.round((x[i] ?? 0) / (1 << halved)) + 2048);
    out[at++] = halved;
    for (let i = 0; i < BLOCK; i += 2) {
      const p = small(i), q = small(i + 1);
      out[at++] = p & 255; out[at++] = p >> 8 | (q & 15) << 4; out[at++] = q >> 4;
    }
  }
  return out;
}

// request: {date, start, tol, reply, ...}; samples: Int16Array; publicKey: a JWK; birds: what birds.js cut, as bytes, or
// null. Returns the locked bytes.
export async function lock(request, samples, publicKey, birds = null) {
  if (birds) request = {...request, birds: birds.length};
  const about = text.encode(JSON.stringify(request)), size = new Uint8Array(4);
  new DataView(size.buffer).setUint32(0, about.length, true);
  const once = crypto.getRandomValues(new Uint8Array(32)), iv = crypto.getRandomValues(new Uint8Array(12));
  const aes = await crypto.subtle.importKey("raw", once, "AES-GCM", false, ["encrypt"]);
  const rsa = await crypto.subtle.importKey("jwk", publicKey, {name: "RSA-OAEP", hash: "SHA-256"}, false, ["encrypt"]);
  const wrapped = await crypto.subtle.encrypt({name: "RSA-OAEP"}, rsa, once);
  const locked = await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: text.encode(MAGIC)}, aes, join(size, about, ...birds ? [birds] : [], squeeze(samples)));
  return join(text.encode(MAGIC), wrapped, iv, locked);
}

// The answer as an object. Throws if the key is another one or the file is damaged.
export async function openAnswer(bytes, replyKey) {
  if (new TextDecoder().decode(bytes.slice(0, 8)) !== ANSWER) throw new Error("this is not an answer");
  const aes = await crypto.subtle.importKey("raw", toBytes(replyKey), "AES-GCM", false, ["decrypt"]);
  const packed = await crypto.subtle.decrypt({name: "AES-GCM", iv: bytes.slice(8, 20), additionalData: text.encode(ANSWER)}, aes, bytes.slice(20));
  const stream = new Blob([packed]).stream().pipeThrough(new DecompressionStream("gzip"));
  return JSON.parse(await new Response(stream).text());
}
