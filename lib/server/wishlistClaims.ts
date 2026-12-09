import 'server-only'
import { createHash } from 'node:crypto'
import { del, list, put } from '@vercel/blob'

// Who has marked a wishlist item as bought.
//
// Each mark is one tiny blob at
//   wishlist/<listId>/claims/<itemId>/<tokenHash>.json
// so reading the marks is a single authenticated `list` call. That call is
// never served from a CDN cache, and no read-modify-write of a shared file is
// needed. The token hash lets the browser that made a mark undo it later.
//
// The store is connected to the Vercel project, which sets BLOB_STORE_ID and
// lets the SDK sign in with the deployment's OIDC token. A read-write token
// in BLOB_READ_WRITE_TOKEN works too.
//
// Without either (local dev and the Playwright run) marks live in memory. On
// Vercel a missing store is reported instead, because memory would silently
// lose marks between serverless instances.

type Claim = { itemId: string; tokenHash: string }

export class WishlistStorageUnavailable extends Error {
  constructor() {
    super('Wishlist storage is not configured')
  }
}

const memory = new Map<string, Set<string>>()
let blobAccess: 'private' | 'public' = process.env.WISHLIST_BLOB_ACCESS === 'public' ? 'public' : 'private'

function storage(): 'blob' | 'memory' {
  if (process.env.BLOB_STORE_ID || process.env.BLOB_READ_WRITE_TOKEN) return 'blob'
  if (process.env.VERCEL) throw new WishlistStorageUnavailable()
  return 'memory'
}

const prefix = (listId: string) => `wishlist/${listId}/claims/`
const memoryKey = (listId: string, itemId: string) => `${listId}:${itemId}`

export function hashToken(token: string) {
  return createHash('sha256').update(token).digest('hex').slice(0, 40)
}

export async function listClaims(listId: string): Promise<Claim[]> {
  if (storage() === 'memory') {
    const claims: Claim[] = []
    memory.forEach((hashes, key) => {
      if (!key.startsWith(`${listId}:`)) return
      const itemId = key.slice(listId.length + 1)
      hashes.forEach((tokenHash) => claims.push({ itemId, tokenHash }))
    })
    return claims
  }

  const claims: Claim[] = []
  let cursor: string | undefined
  do {
    const page = await list({ prefix: prefix(listId), cursor, limit: 1000 })
    for (const blob of page.blobs) {
      const [itemId, file] = blob.pathname.slice(prefix(listId).length).split('/')
      if (itemId && file?.endsWith('.json')) claims.push({ itemId, tokenHash: file.slice(0, -'.json'.length) })
    }
    cursor = page.hasMore ? page.cursor : undefined
  } while (cursor)
  return claims
}

export async function addClaim(listId: string, itemId: string, tokenHash: string) {
  if (storage() === 'memory') {
    const key = memoryKey(listId, itemId)
    memory.set(key, (memory.get(key) ?? new Set()).add(tokenHash))
    return
  }

  const pathname = `${prefix(listId)}${itemId}/${tokenHash}.json`
  const body = JSON.stringify({ at: new Date().toISOString() })
  const write = (access: 'private' | 'public') =>
    put(pathname, body, { access, addRandomSuffix: false, allowOverwrite: true, contentType: 'application/json' })
  try {
    await write(blobAccess)
  } catch {
    // A store is either private or public. Try the other kind once and
    // remember which one worked.
    const other = blobAccess === 'private' ? 'public' : 'private'
    await write(other)
    blobAccess = other
  }
}

export async function removeClaim(listId: string, itemId: string, tokenHash: string) {
  if (storage() === 'memory') {
    const hashes = memory.get(memoryKey(listId, itemId))
    if (!hashes?.delete(tokenHash)) return false
    if (hashes.size === 0) memory.delete(memoryKey(listId, itemId))
    return true
  }

  const claims = await listClaims(listId)
  if (!claims.some((claim) => claim.itemId === itemId && claim.tokenHash === tokenHash)) return false
  await del(`${prefix(listId)}${itemId}/${tokenHash}.json`)
  return true
}
