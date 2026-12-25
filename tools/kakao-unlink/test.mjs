// node tools/kakao-unlink/test.mjs
import assert from 'node:assert'
import { handle } from './index.ts'
let got = []; const save = async (u, t) => { got.push([u, t]) }, H = { authorization: 'KakaoAK testkey' }, U = 'https://x/f'
assert.equal((await handle(new Request(U + '?app_id=1&user_id=123&referrer_type=UNLINK_FROM_APPS', { headers: H }), 'testkey', save)).status, 200)
assert.equal((await handle(new Request(U, { method: 'POST', headers: H, body: new URLSearchParams({ app_id: '1', user_id: '456', referrer_type: 'ACCOUNT_DELETE' }) }), 'testkey', save)).status, 200)
assert.deepEqual(got, [['123', 'UNLINK_FROM_APPS'], ['456', 'ACCOUNT_DELETE']]); got = []
for (const [h, k] of [[{ authorization: 'KakaoAK wrong' }, 'testkey'], [{}, 'testkey'], [{ authorization: 'KakaoAK ' }, '']]) assert.equal((await handle(new Request(U + '?user_id=1', { headers: h }), k, save)).status, 401)
await handle(new Request(U + "?user_id=1'or", { headers: H }), 'testkey', save); assert.equal(got.length, 0)
assert.equal((await handle(new Request(U + '?user_id=9', { headers: H }), 'testkey', async () => { throw 1 })).status, 200)
console.log('통과')
