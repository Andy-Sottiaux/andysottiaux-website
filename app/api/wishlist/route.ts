import { NextResponse } from 'next/server'
import { WISHLIST } from '@/content/wishlist'
import { addClaim, hashToken, listClaims, removeClaim, WishlistStorageUnavailable } from '@/lib/server/wishlistClaims'

// Which items on /wishlist someone has already bought.
//
// GET returns the ids that are marked. POST marks an item ("claim") or undoes
// a mark made from the same browser ("release"). The page only calls this
// after a shopper asks to see what is taken, so Andy never loads it by
// opening his own list.

export const dynamic = 'force-dynamic'

const NO_STORE = { 'Cache-Control': 'no-store' }
const ITEM_IDS = new Set<string>(WISHLIST.items.map((item) => item.id))
const TOKEN_PATTERN = /^[A-Za-z0-9-]{16,80}$/

type Body = { itemId?: unknown; action?: unknown; token?: unknown }

async function claimedIds() {
  const claims = await listClaims(WISHLIST.id)
  return Array.from(new Set(claims.map((claim) => claim.itemId))).filter((id) => ITEM_IDS.has(id))
}

function failure(error: unknown) {
  if (error instanceof WishlistStorageUnavailable) {
    return NextResponse.json({ error: 'unavailable' }, { status: 503, headers: NO_STORE })
  }
  console.error('wishlist', error)
  return NextResponse.json({ error: 'failed' }, { status: 502, headers: NO_STORE })
}

// Browsers send Origin on every POST. Marks may only come from this site.
function sameOrigin(request: Request) {
  const origin = request.headers.get('origin')
  if (!origin) return true
  try {
    return new URL(origin).host === request.headers.get('host')
  } catch {
    return false
  }
}

export async function GET() {
  try {
    return NextResponse.json({ claimed: await claimedIds() }, { headers: NO_STORE })
  } catch (error) {
    return failure(error)
  }
}

export async function POST(request: Request) {
  if (!sameOrigin(request)) {
    return NextResponse.json({ error: 'forbidden' }, { status: 403, headers: NO_STORE })
  }

  let body: Body
  try {
    body = (await request.json()) as Body
  } catch {
    return NextResponse.json({ error: 'bad-request' }, { status: 400, headers: NO_STORE })
  }

  const { itemId, action, token } = body
  if (
    typeof itemId !== 'string' ||
    !ITEM_IDS.has(itemId) ||
    (action !== 'claim' && action !== 'release') ||
    typeof token !== 'string' ||
    !TOKEN_PATTERN.test(token)
  ) {
    return NextResponse.json({ error: 'bad-request' }, { status: 400, headers: NO_STORE })
  }

  try {
    const tokenHash = hashToken(token)
    if (action === 'claim') {
      const claims = await listClaims(WISHLIST.id)
      const takenByOther = claims.some((claim) => claim.itemId === itemId && claim.tokenHash !== tokenHash)
      if (takenByOther) {
        return NextResponse.json({ error: 'taken', claimed: await claimedIds() }, { status: 409, headers: NO_STORE })
      }
      await addClaim(WISHLIST.id, itemId, tokenHash)
    } else if (!(await removeClaim(WISHLIST.id, itemId, tokenHash))) {
      return NextResponse.json({ error: 'not-yours', claimed: await claimedIds() }, { status: 403, headers: NO_STORE })
    }
    return NextResponse.json({ claimed: await claimedIds() }, { headers: NO_STORE })
  } catch (error) {
    return failure(error)
  }
}
