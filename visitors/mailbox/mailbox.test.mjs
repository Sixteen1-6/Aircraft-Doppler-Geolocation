// Tests of the mailbox in Cloudflare's own runtime, with a stand-in for GitHub: npm ci && node --test
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {convertV4MiniflareOptions, Miniflare, Response} from 'miniflare';

const {vars} = JSON.parse(readFileSync(new URL('wrangler.json', import.meta.url))), PAGE = 'https://sixteen1-6.github.io';
const HOME = 'https://doppler-mailbox.example.workers.dev', GITHUB = 'https://token.actions.githubusercontent.com';
const url64 = x => Buffer.from(typeof x === 'string' ? x : JSON.stringify(x)).toString('base64url');
const how = {name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1])};
const pair = await crypto.subtle.generateKey(how, true, ['sign', 'verify']), stranger = await crypto.subtle.generateKey(how, true, ['sign', 'verify']);
const jwk = {...await crypto.subtle.exportKey('jwk', pair.publicKey), kid: 'k1'};

async function token(change = {}, key = pair.privateKey) {
  const now = Math.floor(Date.now() / 1000), head = url64({alg: 'RS256', kid: 'k1'}), body = url64({
    iss: GITHUB, aud: HOME, repository: vars.REPO, event_name: 'workflow_dispatch', nbf: now - 60, exp: now + 300,
    workflow_ref: `${vars.REPO}/.github/workflows/locate.yml@refs/heads/main`, ...change});
  return `${head}.${body}.${Buffer.from(await crypto.subtle.sign(how, key, Buffer.from(`${head}.${body}`))).toString('base64url')}`;
}

/** A mailbox, and what it asked GitHub to start. */
async function open(t, change = {}) {
  const hub = {started: [], well: true};
  const mf = new Miniflare(convertV4MiniflareOptions({
    modules: true, scriptPath: new URL('mailbox.js', import.meta.url).pathname, compatibilityDate: '2026-12-01',
    durableObjects: {MAILBOX: {className: 'Mailbox', useSQLite: true}}, bindings: {...vars, MAILBOX_TOKEN: 'secret', ...change},
    async outboundService(request) {
      if (request.url === `${GITHUB}/.well-known/jwks`) return Response.json({keys: [jwk]});
      assert.equal(request.url, `https://api.github.com/repos/${vars.REPO}/actions/workflows/locate.yml/dispatches`);
      assert.equal(request.headers.get('Authorization'), 'Bearer secret');
      const {ref, inputs} = await request.json();
      assert.deepEqual([ref, inputs.mailbox], ['main', HOME]);
      if (!hub.well) return new Response('no', {status: 503});
      hub.started.push(inputs.name);
      return Response.json({});
    }}));
  t.after(() => mf.dispose());
  const ask = async (method, path, {body, from = '1.2.3.4', run, origin = PAGE} = {}) => {
    const r = await mf.dispatchFetch(HOME + path, {method, body, headers: {Origin: origin, 'CF-Connecting-IP': from, ...run && {Authorization: `Bearer ${run}`}}});
    return {status: r.status, headers: r.headers, bytes: r.headers.get('Content-Type')?.includes('json') ? null : Buffer.from(await r.clone().arrayBuffer()), ...r.headers.get('Content-Type')?.includes('json') ? await r.json() : {}};
  };
  return {hub, ask};
}

const name = n => n.toString(16).padStart(20, '0'), LOCKED = Buffer.concat([Buffer.from('DOPPLER1'), Buffer.alloc((1 << 20) + 500, 7)]);
const pieces = [LOCKED.subarray(0, 1 << 20), LOCKED.subarray(1 << 20)];
async function send(ask, n, from) {
  for (const [i, body] of pieces.entries()) {
    const r = await ask('PUT', `/${name(n)}/${i}`, {body, from});
    if (r.status !== 200) return r;
  }
  return ask('POST', `/${name(n)}`, {from});
}

test('from the page to the search and back', async t => {
  const {hub, ask} = await open(t), run = await token();
  assert.equal((await ask('GET', `/${name(1)}`)).status, 404);
  const sent = await send(ask, 1);
  assert.deepEqual([sent.status, sent.state, hub.started], [200, 'starting', [name(1)]]);
  assert.equal(sent.headers.get('Access-Control-Allow-Origin'), PAGE);
  assert.equal((await ask('PUT', `/${name(1)}/0`, {body: pieces[0]})).why, 'sent');       // nothing can be changed any more
  assert.equal((await ask('POST', `/${name(1)}`)).state, 'starting');                      // asked twice, started once
  const got = [await ask('GET', `/${name(1)}/0`, {run}), await ask('GET', `/${name(1)}/1`, {run})];
  assert.ok(Buffer.concat(got.map(g => g.bytes)).equals(LOCKED));
  assert.equal((await ask('GET', `/${name(1)}/2`, {run})).status, 404);
  assert.equal((await ask('GET', `/${name(1)}`)).state, 'searching');
  assert.equal((await ask('PUT', `/${name(1)}/progress`, {run, body: Buffer.from([1, 2, 255])})).status, 200);
  assert.equal((await ask('GET', `/${name(1)}`)).progress, 'AQL/');
  assert.equal((await ask('POST', `/${name(1)}/done`, {run})).status, 200);
  assert.equal((await ask('GET', `/${name(1)}`)).state, 'done');
  assert.equal((await ask('GET', `/${name(1)}/0`, {run})).status, 404);                    // the recording is gone
  assert.deepEqual(hub.started, [name(1)]);
  assert.equal((await ask('GET', '/')).left, vars.PER_DAY - 1);
});

test('only a run of locate.yml gets a recording', async t => {
  const {ask} = await open(t);
  await send(ask, 1);
  const now = Math.floor(Date.now() / 1000), refused = [undefined, 'nonsense', await token({}, stranger.privateKey), await token({aud: 'https://elsewhere.org'}),
    await token({repository: 'someone/else'}), await token({exp: now - 1}), await token({iss: 'https://elsewhere.org'}), await token({event_name: 'pull_request'}),
    await token({workflow_ref: `${vars.REPO}/.github/workflows/other.yml@refs/heads/main`}), await token({workflow_ref: `${vars.REPO}/.github/workflows/locate.yml@refs/heads/x`})];
  for (const run of refused) {
    for (const [method, path] of [['GET', '/0'], ['PUT', '/progress'], ['POST', '/done'], ['POST', '/later']]) {
      assert.equal((await ask(method, `/${name(1)}${path}`, {run, body: method === 'PUT' ? 'x' : undefined})).status, 403);
    }
  }
  assert.equal((await ask('GET', `/${name(1)}`)).state, 'starting');
});

test('the day\u2019s limit, and the line behind it', async t => {
  const {hub, ask} = await open(t), run = await token();
  for (let n = 1; n <= vars.PER_DAY + 2; n++) await send(ask, n, `10.0.0.${n}`);
  assert.equal(hub.started.length, vars.PER_DAY);
  const second = await ask('GET', `/${name(vars.PER_DAY + 2)}`), midnight = Math.ceil(Date.now() / 864e5) * 864e5;
  assert.deepEqual([second.state, second.ahead, second.opens], ['waiting', 1, midnight]);
  await ask('POST', `/${name(1)}/done`, {run});
  assert.equal(hub.started.length, vars.PER_DAY);                                          // a finished one counts still
  assert.equal((await ask('GET', '/')).left, 0);
});

test('a search that GitHub counts as one too many goes back in line', async t => {
  const {hub, ask} = await open(t), run = await token();
  await send(ask, 1);
  await ask('POST', `/${name(1)}/later`, {run});
  const at = await ask('GET', `/${name(1)}`);
  assert.deepEqual([at.state, at.opens % 864e5, hub.started.length], ['waiting', 0, 1]);
  await send(ask, 2);
  assert.equal(hub.started.length, 1);
});

test('GitHub is away for a while', async t => {
  const {hub, ask} = await open(t);
  hub.well = false;
  const sent = await send(ask, 1);
  assert.deepEqual([sent.state, sent.trouble, hub.started.length], ['waiting', true, 0]);
  hub.well = true;
  await send(ask, 2, '9.9.9.9');
  assert.deepEqual(hub.started, [name(1), name(2)]);                                       // the older one first
  assert.equal((await ask('GET', `/${name(1)}`)).trouble, undefined);
});

test('one visitor can\u2019t take all of it', async t => {
  const {ask} = await open(t, {PER_DAY: 10}), house = n => `2001:db8:1:2:${n}::1`;
  for (let n = 1; n <= vars.PER_VISITOR; n++) assert.equal((await send(ask, n, house(n))).status, 200);
  assert.deepEqual([(await send(ask, 50, house(9))).why, (await send(ask, 51, '2001:db8:1:3::1')).status], ['visitor', 200]);
  for (const n of [60, 61]) assert.equal((await ask('PUT', `/${name(n)}/0`, {body: pieces[0], from: '5.5.5.5'})).status, 200);
  assert.equal((await ask('PUT', `/${name(62)}/0`, {body: pieces[0], from: '5.5.5.5'})).why, 'busy');
  const {ask: small} = await open(t, {PER_DAY: 1, LINE: 2});
  for (let n = 1; n <= 3; n++) assert.equal((await send(small, n, `10.0.0.${n}`)).status, 200);
  assert.deepEqual((({status, why}) => [status, why])(await send(small, 4, '10.0.0.4')), [503, 'full']);
});

test('what the page would not send is refused', async t => {
  const {ask} = await open(t);
  assert.equal((await ask('PUT', `/${name(1)}/0`, {body: 'a picture'})).status, 400);
  assert.equal((await ask('PUT', `/${name(1)}/1`, {body: pieces[0]})).status, 400);
  assert.equal((await ask('PUT', `/${name(1)}/0`, {body: Buffer.concat([pieces[0], Buffer.from('x')])})).status, 413);
  assert.equal((await ask('PUT', `/${name(1)}/24`, {body: pieces[0]})).status, 413);
  await ask('PUT', `/${name(1)}/0`, {body: pieces[0]});
  await ask('PUT', `/${name(1)}/2`, {body: pieces[1]});
  assert.equal((await ask('POST', `/${name(1)}`)).status, 400);                            // piece 1 is missing
  for (const path of ['/', '/x', `/${name(1)}/later/0`, '/../etc']) assert.ok((await ask('PUT', path, {body: 'x'})).status >= 400);
  assert.equal((await ask('GET', '/', {origin: 'https://elsewhere.org'})).headers.get('Access-Control-Allow-Origin'), null);
  assert.equal((await ask('OPTIONS', `/${name(1)}/0`)).headers.get('Access-Control-Allow-Methods'), 'GET, PUT, POST');
});
