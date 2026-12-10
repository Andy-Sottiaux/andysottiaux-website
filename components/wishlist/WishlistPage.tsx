'use client'

import Image from 'next/image'
import Link from 'next/link'
import { Check, Eye, EyeOff } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type CSSProperties, type MouseEvent } from 'react'
import { WISHLIST, type WishlistItem } from '@/content/wishlist'
import { BoughtNudge, BuySheet, type NudgeStage, type SheetStage } from './BuyerPrompts'
import WishlistIntro from './WishlistIntro'
import styles from './wishlist.module.css'

// The page is a wrapped present: wrapping paper, a ribbon with a bow, and kraft
// gift tags. The list itself is plain content. The only moving part is
// "shopper view": a
// shopper taps one button to see what is already bought and to mark their own
// gift. Andy never taps it, so his list never shows what is taken.

const KEYS = {
  shopper: `wishlist:${WISHLIST.id}:shopper`,
  mine: `wishlist:${WISHLIST.id}:mine`,
  token: 'wishlist:token',
  /** The gift a shopper last went to look at without marking it: { id, at }. */
  pending: `wishlist:${WISHLIST.id}:pending`,
}

// Ask "Did you get it?" when a shopper comes back after at least this long away, and for up to two
// weeks after they looked.
const AWAY_MS = 3000
const PENDING_MAX_MS = 14 * 24 * 60 * 60 * 1000

type ClaimResult = 'ok' | 'taken' | 'not-yours' | 'error'

function readPending(): { id: string; at: number } | null {
  try {
    const parsed = JSON.parse(readStore(KEYS.pending) ?? 'null') as { id?: unknown; at?: unknown } | null
    if (parsed && typeof parsed.id === 'string' && typeof parsed.at === 'number') return { id: parsed.id, at: parsed.at }
  } catch {
    // Ignore a damaged value.
  }
  return null
}

// A modified click (new tab, new window) should do what links normally do.
function plainClick(event: MouseEvent) {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey
}

type LoadState = 'idle' | 'loading' | 'ready' | 'error'

function readStore(key: string) {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

function writeStore(key: string, value: string | null) {
  try {
    if (value === null) window.localStorage.removeItem(key)
    else window.localStorage.setItem(key, value)
  } catch {
    // Private browsing: the page still works for this visit.
  }
}

function readMine(): string[] {
  try {
    const parsed: unknown = JSON.parse(readStore(KEYS.mine) ?? '[]')
    return Array.isArray(parsed) ? parsed.filter((id): id is string => typeof id === 'string') : []
  } catch {
    return []
  }
}

function shopperToken() {
  const saved = readStore(KEYS.token)
  if (saved) return saved
  const token =
    typeof crypto !== 'undefined' && 'randomUUID' in crypto
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}-${Math.random().toString(36).slice(2)}`
  writeStore(KEYS.token, token)
  return token
}

async function loadClaimed(): Promise<string[]> {
  const response = await fetch('/api/wishlist', { cache: 'no-store' })
  if (!response.ok) throw new Error(`wishlist ${response.status}`)
  const data = (await response.json()) as { claimed?: unknown }
  return Array.isArray(data.claimed) ? data.claimed.filter((id): id is string => typeof id === 'string') : []
}

// A slight, fixed tilt per tag, so the grid reads as hand-hung tags.
const TILTS = [-0.9, 0.7, -0.4, 1, -0.7, 0.5, -1, 0.8]

function Bow() {
  return (
    <svg className={styles.bow} viewBox="0 0 240 170" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="wishlist-bow-satin" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#de4a54" />
          <stop offset="0.55" stopColor="#b3242f" />
          <stop offset="1" stopColor="#86161f" />
        </linearGradient>
        <linearGradient id="wishlist-bow-tail" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#b3242f" />
          <stop offset="1" stopColor="#7a111a" />
        </linearGradient>
      </defs>
      <path d="M114 74C106 100 92 128 74 160L88 152L98 166C112 136 120 104 122 78Z" fill="url(#wishlist-bow-tail)" />
      <path
        d="M126 74C134 100 148 128 166 160L152 152L142 166C128 136 120 104 118 78Z"
        fill="url(#wishlist-bow-tail)"
      />
      <path d="M118 64C100 40 60 8 34 22C10 35 22 72 60 80C82 85 104 76 118 68Z" fill="url(#wishlist-bow-satin)" />
      <path d="M116 66C98 56 70 44 54 50C44 55 50 66 66 70C84 74 102 71 116 68Z" fill="#7a111a" opacity="0.8" />
      <path d="M110 58C92 40 62 22 44 28C62 26 88 40 110 60Z" fill="#f2949a" opacity="0.55" />
      <path
        d="M122 64C140 40 180 8 206 22C230 35 218 72 180 80C158 85 136 76 122 68Z"
        fill="url(#wishlist-bow-satin)"
      />
      <path d="M124 66C142 56 170 44 186 50C196 55 190 66 174 70C156 74 138 71 124 68Z" fill="#7a111a" opacity="0.8" />
      <path d="M130 58C148 40 178 22 196 28C178 26 152 40 130 60Z" fill="#f2949a" opacity="0.55" />
      <rect x="105" y="51" width="30" height="27" rx="9" fill="#a51f2a" />
      <path
        d="M110 57C116 54 124 54 130 57"
        stroke="#ec7a82"
        strokeWidth="2.5"
        strokeLinecap="round"
        fill="none"
        opacity="0.8"
      />
    </svg>
  )
}

export default function WishlistPage() {
  const [shopper, setShopper] = useState(false)
  const [claimed, setClaimed] = useState<string[]>([])
  const [load, setLoad] = useState<LoadState>('idle')
  const [mine, setMine] = useState<string[]>([])
  const [confirming, setConfirming] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [problem, setProblem] = useState<{ itemId: string; text: string } | null>(null)
  const [introRun, setIntroRun] = useState(0)
  const [sheet, setSheet] = useState<{ item: WishlistItem; stage: SheetStage } | null>(null)
  const [nudge, setNudge] = useState<{ item: WishlistItem; stage: NudgeStage } | null>(null)
  const awaySince = useRef<number | null>(null)

  const refresh = useCallback(async () => {
    setLoad((current) => (current === 'ready' ? current : 'loading'))
    try {
      setClaimed(await loadClaimed())
      setLoad('ready')
    } catch {
      setLoad((current) => (current === 'ready' ? current : 'error'))
    }
  }, [])

  // A returning shopper stays in shopper view.
  useEffect(() => {
    if (readStore(KEYS.shopper) !== '1') return
    setMine(readMine())
    setShopper(true)
    void refresh()
  }, [refresh])

  // Someone else may have bought something while this tab sat open.
  useEffect(() => {
    if (!shopper) return
    const onVisible = () => {
      if (document.visibilityState === 'visible') void refresh()
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => document.removeEventListener('visibilitychange', onVisible)
  }, [shopper, refresh])

  const openShopperView = () => {
    writeStore(KEYS.shopper, '1')
    setMine(readMine())
    setShopper(true)
    void refresh()
  }

  const closeShopperView = () => {
    writeStore(KEYS.shopper, null)
    setShopper(false)
    setConfirming(null)
    setProblem(null)
  }

  // Marks or unmarks a gift for this browser, and keeps the bought list and "mine" in step.
  const claimItem = useCallback(async (item: WishlistItem, action: 'claim' | 'release'): Promise<ClaimResult> => {
    try {
      const response = await fetch('/api/wishlist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ itemId: item.id, action, token: shopperToken() }),
      })
      const data = (await response.json().catch(() => ({}))) as { claimed?: unknown }
      if (Array.isArray(data.claimed)) setClaimed(data.claimed.filter((id): id is string => typeof id === 'string'))
      if (response.ok) {
        const current = readMine()
        const next =
          action === 'release' ? current.filter((id) => id !== item.id) : current.includes(item.id) ? current : [...current, item.id]
        writeStore(KEYS.mine, JSON.stringify(next))
        setMine(next)
        if (action === 'claim' && readPending()?.id === item.id) writeStore(KEYS.pending, null)
        return 'ok'
      }
      if (response.status === 409) return 'taken'
      if (response.status === 403) return 'not-yours'
      return 'error'
    } catch {
      return 'error'
    }
  }, [])

  const send = async (item: WishlistItem, action: 'claim' | 'release') => {
    setBusy(item.id)
    setProblem(null)
    const result = await claimItem(item, action)
    if (result === 'taken') setProblem({ itemId: item.id, text: 'Someone marked this as bought a moment ago.' })
    else if (result !== 'ok') setProblem({ itemId: item.id, text: 'That didn’t save. Try again in a minute.' })
    setBusy(null)
    setConfirming(null)
  }

  // Someone who marks a gift is a shopper: show them shopper view, with their mark and its Undo.
  const becomeShopper = useCallback(() => {
    writeStore(KEYS.shopper, '1')
    setShopper(true)
    void refresh()
  }, [refresh])

  // After: ask about the gift they went to look at, if they haven't marked it.
  const askAboutPending = useCallback(() => {
    const pending = readPending()
    if (!pending) return
    const item = WISHLIST.items.find((entry) => entry.id === pending.id)
    if (!item || Date.now() - pending.at > PENDING_MAX_MS || readMine().includes(item.id)) {
      writeStore(KEYS.pending, null)
      return
    }
    setNudge((current) => current ?? { item, stage: 'ask' })
  }, [])

  // On a later visit, and whenever they come back to this tab from the store.
  useEffect(() => {
    const timer = window.setTimeout(askAboutPending, 1500)
    const onVisibility = () => {
      if (document.visibilityState === 'hidden') {
        awaySince.current = Date.now()
        return
      }
      const away = awaySince.current
      awaySince.current = null
      if (away !== null && Date.now() - away >= AWAY_MS) askAboutPending()
    }
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [askAboutPending])

  const rememberLooking = (item: WishlistItem) => {
    if (readMine().includes(item.id)) return
    writeStore(KEYS.pending, JSON.stringify({ id: item.id, at: Date.now() }))
  }

  // Before: a store link asks "Getting this for Andy?" first, unless the shopper already knows it's taken.
  const onStoreClick = (item: WishlistItem, event: MouseEvent<HTMLAnchorElement>) => {
    const known = shopper && load === 'ready' && claimed.includes(item.id)
    if (known) return
    if (!plainClick(event)) {
      rememberLooking(item)
      return
    }
    event.preventDefault()
    setNudge(null)
    setSheet({ item, stage: 'ask' })
  }

  const sheetYes = async () => {
    if (!sheet) return
    const { item } = sheet
    setSheet({ item, stage: 'saving' })
    const result = await claimItem(item, 'claim')
    if (result === 'ok') becomeShopper()
    setSheet({ item, stage: result === 'ok' ? 'mine' : result === 'taken' ? 'taken' : 'error' })
  }

  const sheetJustLooking = () => {
    if (!sheet) return
    window.open(sheet.item.href, '_blank', 'noopener,noreferrer')
    rememberLooking(sheet.item)
    setSheet(null)
  }

  const sheetUndo = async () => {
    if (!sheet) return
    await claimItem(sheet.item, 'release')
    setSheet(null)
  }

  const closeSheet = useCallback(() => setSheet(null), [])

  const nudgeYes = async () => {
    if (!nudge) return
    const { item } = nudge
    setNudge({ item, stage: 'saving' })
    const result = await claimItem(item, 'claim')
    if (result === 'ok' || result === 'taken') writeStore(KEYS.pending, null)
    if (result === 'ok') becomeShopper()
    setNudge({ item, stage: result === 'ok' ? 'done' : result === 'taken' ? 'taken' : 'error' })
    if (result === 'ok') window.setTimeout(() => setNudge(null), 3500)
  }

  const nudgeNotYet = () => {
    writeStore(KEYS.pending, null)
    setNudge(null)
  }

  const claimedIds = new Set(claimed)
  const mineIds = new Set(mine)
  const boughtCount = WISHLIST.items.filter((item) => claimedIds.has(item.id)).length

  return (
    <main id="main-content" className={styles.page}>
      <WishlistIntro key={introRun} replay={introRun > 0} />
      <div className={styles.ribbon} aria-hidden="true" />
      <div className={styles.twine} aria-hidden="true">
        <span />
        <span />
      </div>
      <Bow />

      <div className={styles.inner}>
        <div key={introRun} className={styles.heroHang}>
          <header className={styles.heroTag}>
            <h1 className={styles.title}>{WISHLIST.title}</h1>
            <p className={styles.lead}>Here’s what’s on my list this year. Sizes and links are on each one.</p>
          </header>
        </div>

        <section className={styles.shopper} aria-labelledby="shopper-heading" data-shopper={shopper ? 'on' : 'off'}>
          {shopper ? (
            <>
              <div className={styles.shopperText}>
                <h2 id="shopper-heading" className={styles.shopperHeading}>
                  Shopper view is on
                </h2>
                <p className={styles.shopperCopy} role="status">
                  {load === 'ready' && `${boughtCount} of ${WISHLIST.items.length} bought so far. Andy can’t see this.`}
                  {load === 'loading' && 'Checking what’s been bought…'}
                  {load === 'error' && 'Couldn’t check what’s been bought.'}
                </p>
              </div>
              <div className={styles.shopperActions}>
                {load === 'error' && (
                  <button type="button" className={styles.primaryButton} onClick={() => void refresh()}>
                    Try again
                  </button>
                )}
                <button type="button" className={styles.quietButton} onClick={closeShopperView}>
                  <EyeOff aria-hidden="true" size={16} />
                  Hide it
                </button>
              </div>
            </>
          ) : (
            <>
              <div className={styles.shopperText}>
                <h2 id="shopper-heading" className={styles.shopperHeading}>
                  Buying something?
                </h2>
                <p className={styles.shopperCopy}>
                  See what’s already been bought and mark yours, so nobody doubles up. Andy can’t see any of it.
                </p>
              </div>
              <div className={styles.shopperActions}>
                <button type="button" className={styles.primaryButton} onClick={openShopperView}>
                  <Eye aria-hidden="true" size={16} />
                  Show what’s been bought
                </button>
                <p className={styles.shopperHint}>Andy, this button isn’t for you.</p>
              </div>
            </>
          )}
        </section>

        <ul className={styles.grid}>
          {WISHLIST.items.map((item: WishlistItem, index) => {
            const isClaimed = shopper && load === 'ready' && claimedIds.has(item.id)
            const isMine = isClaimed && mineIds.has(item.id)
            const label = `${item.brand} ${item.name}`
            const tilt = { '--tilt': `${TILTS[index % TILTS.length]}deg` } as CSSProperties
            return (
              <li key={item.id} className={styles.tagItem} style={tilt}>
                <article className={styles.tag} data-claimed={isClaimed ? 'true' : undefined}>
                  <a
                    className={styles.window}
                    href={item.href}
                    target="_blank"
                    rel="noopener noreferrer"
                    tabIndex={-1}
                    aria-hidden="true"
                    onClick={(event) => onStoreClick(item, event)}
                  >
                    {item.image ? (
                      <Image
                        src={item.image.src}
                        alt=""
                        fill
                        priority={index < 2}
                        sizes="(min-width: 1024px) 320px, (min-width: 640px) 44vw, 88vw"
                        style={{
                          objectFit: item.image.fit ?? 'cover',
                          objectPosition: item.image.position ?? 'center',
                        }}
                      />
                    ) : (
                      <span className={styles.placeholder}>
                        <span className={styles.placeholderBrand}>{item.brand}</span>
                        <span className={styles.placeholderDetail}>{item.detail}</span>
                      </span>
                    )}
                    {isClaimed && <span className={styles.stamp}>Bought</span>}
                  </a>

                  <div className={styles.tagBody}>
                    <p className={styles.brand}>{item.brand}</p>
                    <h2 className={styles.name}>{item.name}</h2>
                    <p className={styles.detail}>{item.detail}</p>
                    {item.image && <span className={styles.srOnly}>Photo: {item.image.alt}.</span>}

                    <dl className={styles.facts} hidden={!item.size && !item.price}>
                      {item.size && (
                        <div className={styles.fact}>
                          <dt>Size</dt>
                          <dd>{item.size}</dd>
                        </div>
                      )}
                      {item.price && (
                        <div className={styles.fact}>
                          <dt>Price</dt>
                          <dd>{item.price}</dd>
                        </div>
                      )}
                    </dl>
                    {item.note && <p className={styles.note}>{item.note}</p>}
                  </div>

                  <div className={styles.actions}>
                    <a
                      className={styles.storeLink}
                      href={item.href}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(event) => onStoreClick(item, event)}
                    >
                      View at {item.store}
                      <span className={styles.srOnly}>: {label}</span>
                    </a>

                    {shopper && (
                      <div className={styles.claim} aria-live="polite">
                        {load !== 'ready' ? null : isMine ? (
                          <div className={styles.claimRow}>
                            <p className={styles.claimDone}>
                              <Check aria-hidden="true" size={16} />
                              You marked this as bought.
                            </p>
                            <button
                              type="button"
                              className={styles.linkButton}
                              disabled={busy === item.id}
                              onClick={() => void send(item, 'release')}
                              aria-label={`Undo: ${label} is not bought`}
                            >
                              Undo
                            </button>
                          </div>
                        ) : isClaimed ? (
                          <p className={styles.claimDone}>
                            <Check aria-hidden="true" size={16} />
                            Someone already bought this.
                          </p>
                        ) : confirming === item.id ? (
                          <div className={styles.confirm}>
                            <p className={styles.confirmText}>Mark this as bought for other shoppers?</p>
                            <div className={styles.confirmButtons}>
                              <button
                                type="button"
                                className={styles.primaryButton}
                                disabled={busy === item.id}
                                onClick={() => void send(item, 'claim')}
                              >
                                {busy === item.id ? 'Saving…' : 'Yes, I bought it'}
                              </button>
                              <button type="button" className={styles.quietButton} onClick={() => setConfirming(null)}>
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <button
                            type="button"
                            className={styles.claimButton}
                            onClick={() => {
                              setProblem(null)
                              setConfirming(item.id)
                            }}
                            aria-label={`I bought this: ${label}`}
                          >
                            I bought this
                          </button>
                        )}
                        {problem?.itemId === item.id && <p className={styles.problem}>{problem.text}</p>}
                      </div>
                    )}
                  </div>
                </article>
              </li>
            )
          })}
        </ul>

        <footer className={styles.footer}>
          <p className={styles.signoff}>Merry Christmas</p>
          <p className={styles.updated}>Updated {WISHLIST.updated}</p>
          <button type="button" className={styles.replay} onClick={() => setIntroRun((run) => run + 1)}>
            Watch the hockey intro again
          </button>
          <Link href="/" className={styles.footerLink}>
            andysottiaux.com
          </Link>
        </footer>
      </div>

      {sheet && (
        <BuySheet
          item={sheet.item}
          stage={sheet.stage}
          onYes={() => void sheetYes()}
          onJustLooking={sheetJustLooking}
          onUndo={() => void sheetUndo()}
          onClose={closeSheet}
        />
      )}
      {nudge && !sheet && (
        <BoughtNudge item={nudge.item} stage={nudge.stage} onYes={() => void nudgeYes()} onNotYet={nudgeNotYet} />
      )}
    </main>
  )
}
