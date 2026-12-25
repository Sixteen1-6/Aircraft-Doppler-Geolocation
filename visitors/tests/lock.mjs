// The page's side of the two locks, for test_visitors.py: node lock.mjs lock|open < JSON > JSON
import {lock, nameOf, openAnswer} from "../../site/locate/lock.js";
let text = "";
for await (const piece of process.stdin) text += piece;
const q = JSON.parse(text), hex = b => Buffer.from(b).toString("base64");
if (process.argv[2] === "lock") {
  const wide = q.wide ?? 65536, samples = Int16Array.from({length: q.samples}, (_, i) => (i * 7919) % wide - wide / 2);
  const locked = await lock(q.request, samples, q.key, q.birds ? new Uint8Array(Buffer.from(q.birds, "base64")) : null);
  console.log(JSON.stringify({locked: hex(locked), name: await nameOf(q.request.reply)}));
} else {
  console.log(JSON.stringify(await openAnswer(new Uint8Array(Buffer.from(q.answer, "base64")), q.reply)));
}
