'use client'

import { X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type CSSProperties, type MouseEvent } from 'react'
import { WISHLIST, WISHLIST_DOCK_HIDDEN_KEY, WISHLIST_POPUP_SEEN_KEY } from '@/content/wishlist'
import styles from './wishlistPopup.module.css'

// The homepage invitation to the Christmas list, until Christmas is over.
//
// First visit: a wrapped present drops into the middle of the screen and wiggles. "Unwrap it" pulls
// off the bow and lid, floods the screen with the list's wrapping paper and opens the list, where the
// hockey intro plays. "Maybe later" tucks the present into the bottom-right corner as a small note.
// Later visits: only the corner note, until the visitor closes it.
//
// The list is opened with a full page load, not a client-side route change, so the intro's boot
// script runs before the first paint there.

const INVITE_AFTER_MS = 1400
const DOCK_AFTER_MS = 900
const UNWRAP_MS = 1150
const DOCK_MS = 560
const LIST = '/wishlist'
const POSTER = '/wishlist/intro/bear-hockey'

type Phase = 'hidden' | 'invite' | 'unwrapping' | 'docking' | 'docked'

function remember(key: string) {
  try {
    window.localStorage.setItem(key, '1')
  } catch {
    // Nothing to remember it in. It still closes for this visit.
  }
}

function calm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

// A modified click (new tab, new window) should do what links normally do.
function plainClick(event: MouseEvent) {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey
}

export default function WishlistPopup() {
  const [phase, setPhase] = useState<Phase>('hidden')
  const [motion, setMotion] = useState<CSSProperties>({})
  const present = useRef<HTMLDivElement>(null)
  const primary = useRef<HTMLAnchorElement>(null)
  const later = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (Date.now() > Date.parse(WISHLIST.popupUntil)) return
    let seen: boolean
    let dockHidden: boolean
    try {
      seen = Boolean(window.localStorage.getItem(WISHLIST_POPUP_SEEN_KEY))
      dockHidden = Boolean(window.localStorage.getItem(WISHLIST_DOCK_HIDDEN_KEY))
    } catch {
      // No storage (private browsing): skip it rather than show it on every visit.
      return
    }
    if (seen && dockHidden) return
    const timer = window.setTimeout(
      () => {
        if (seen) {
          setPhase('docked')
          return
        }
        remember(WISHLIST_POPUP_SEEN_KEY)
        setPhase('invite')
        // Warm up the intro's first frame so the hand-off from the paper is instant.
        const portrait = window.matchMedia('(max-aspect-ratio: 1/1)').matches
        new Image().src = `${POSTER}-${portrait ? 'portrait' : 'landscape'}.jpg`
      },
      seen ? DOCK_AFTER_MS : INVITE_AFTER_MS,
    )
    return () => window.clearTimeout(timer)
  }, [])

  const dismiss = useCallback(() => {
    if (calm() || !present.current) {
      setPhase('docked')
      return
    }
    // Fly the present toward where the corner note's little present will sit.
    const box = present.current.getBoundingClientRect()
    const wide = window.innerWidth >= 640
    const targetX = wide ? window.innerWidth - 20 - 360 + 42 : 12 + 38
    const targetY = window.innerHeight - (wide ? 20 : 12) - 56
    setMotion({
      '--dx': `${targetX - (box.left + box.width / 2)}px`,
      '--dy': `${targetY - (box.top + box.height / 2)}px`,
    } as CSSProperties)
    setPhase('docking')
  }, [])

  const unwrap = useCallback((event: MouseEvent<HTMLAnchorElement>) => {
    if (!plainClick(event)) return
    event.preventDefault()
    if (calm() || !present.current) {
      window.location.assign(LIST)
      return
    }
    const box = present.current.getBoundingClientRect()
    setMotion({
      '--x': `${box.left + box.width / 2}px`,
      '--y': `${box.top + box.height / 2}px`,
    } as CSSProperties)
    setPhase('unwrapping')
  }, [])

  // Each animated phase ends in the next state.
  useEffect(() => {
    if (phase === 'unwrapping') {
      const timer = window.setTimeout(() => window.location.assign(LIST), UNWRAP_MS)
      return () => window.clearTimeout(timer)
    }
    if (phase === 'docking') {
      const timer = window.setTimeout(() => setPhase('docked'), DOCK_MS)
      return () => window.clearTimeout(timer)
    }
  }, [phase])

  // While the invitation is up: keep focus inside it, Escape closes it, and the page doesn't scroll.
  useEffect(() => {
    if (phase !== 'invite') return
    const returnTo = document.activeElement as HTMLElement | null
    const root = document.documentElement
    const overflow = root.style.overflow
    root.style.overflow = 'hidden'
    primary.current?.focus({ preventScroll: true })
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        dismiss()
        return
      }
      if (event.key !== 'Tab') return
      const first = primary.current
      const last = later.current
      if (!first || !last) return
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      } else if (document.activeElement !== first && document.activeElement !== last) {
        event.preventDefault()
        first.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      root.style.overflow = overflow
      if (returnTo && returnTo !== document.body && document.contains(returnTo)) {
        returnTo.focus({ preventScroll: true })
      }
    }
  }, [phase, dismiss])

  if (phase === 'hidden') return null

  if (phase === 'docked') {
    return (
      <aside className={styles.dock} aria-label="Christmas list">
        <span className={styles.dockRibbon} aria-hidden="true" />
        <a href={LIST} className={styles.dockGift} aria-hidden="true" tabIndex={-1}>
          <MiniPresent />
        </a>
        <div className={styles.dockBody}>
          <p className={styles.dockTitle}>My Christmas list is up</p>
          <p className={styles.dockText}>A little surprise first, then sizes and links.</p>
          <a href={LIST} className={styles.dockLink}>
            Unwrap it
          </a>
        </div>
        <button
          type="button"
          className={styles.dockClose}
          onClick={() => {
            remember(WISHLIST_DOCK_HIDDEN_KEY)
            setPhase('hidden')
          }}
          aria-label="Close"
        >
          <X size={16} aria-hidden="true" />
        </button>
      </aside>
    )
  }

  return (
    <div className={styles.overlay} data-phase={phase} style={motion}>
      <div className={styles.backdrop} onClick={phase === 'invite' ? dismiss : undefined} aria-hidden="true" />
      <div
        className={styles.stage}
        role="dialog"
        aria-modal="true"
        aria-labelledby="wishlist-invite-title"
        aria-describedby="wishlist-invite-text"
      >
        <div className={styles.presentWrap} ref={present}>
          <span className={styles.glow} aria-hidden="true" />
          <span className={styles.shadow} aria-hidden="true" />
          {SPARKS.map((spark, index) => (
            <Spark key={index} {...spark} />
          ))}
          <div className={styles.present} aria-hidden="true">
            <div className={styles.box}>
              <span className={styles.ribbonV} />
              <span className={styles.ribbonH} />
            </div>
            <div className={styles.lid}>
              <span className={styles.ribbonV} />
            </div>
            <span className={styles.twine} />
            <span className={styles.tag}>
              <span className={styles.tagHole} />
              Open me
            </span>
            <Bow className={styles.bow} />
          </div>
        </div>

        <div className={styles.copy}>
          <p className={styles.eyebrow}>{WISHLIST.season}</p>
          <h2 id="wishlist-invite-title" className={styles.title}>
            Something’s waiting under the&nbsp;tree
          </h2>
          <p id="wishlist-invite-text" className={styles.text}>
            A little surprise, then my Christmas list, with sizes and links for everything.
          </p>
          <div className={styles.actions}>
            <a ref={primary} href={LIST} className={styles.primary} onClick={unwrap}>
              <span className={styles.sheen} aria-hidden="true" />
              Unwrap it
            </a>
            <button ref={later} type="button" className={styles.later} onClick={dismiss}>
              Maybe later
            </button>
          </div>
        </div>
      </div>
      <div className={styles.paper} aria-hidden="true" />
    </div>
  )
}

// Gold glints around the present. fx/fy is where each one flies when the present is unwrapped.
const SPARKS = [
  { x: -18, y: 22, size: 16, delay: 0, fx: -120, fy: -70 },
  { x: 104, y: 8, size: 11, delay: 0.9, fx: 70, fy: -130 },
  { x: 116, y: 70, size: 14, delay: 1.7, fx: 140, fy: -10 },
  { x: -10, y: 96, size: 10, delay: 2.4, fx: -150, fy: 30 },
  { x: 40, y: -26, size: 9, delay: 1.3, fx: -30, fy: -150 },
  { x: 96, y: 118, size: 9, delay: 0.5, fx: 110, fy: 90 },
]

function Spark({ x, y, size, delay, fx, fy }: (typeof SPARKS)[number]) {
  return (
    <svg
      className={styles.spark}
      viewBox="0 0 24 24"
      aria-hidden="true"
      focusable="false"
      style={
        {
          left: `${x}%`,
          top: `${y}%`,
          width: size,
          height: size,
          animationDelay: `${delay}s`,
          '--fx': `${fx}px`,
          '--fy': `${fy}px`,
        } as CSSProperties
      }
    >
      <path d="M12 0Q12 12 24 12Q12 12 12 24Q12 12 0 12Q12 12 12 0Z" fill="currentColor" />
    </svg>
  )
}

// The same satin bow as the list page.
function Bow({ className }: { className: string }) {
  return (
    <svg className={className} viewBox="0 0 240 170" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="invite-bow-satin" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#de4a54" />
          <stop offset="0.55" stopColor="#b3242f" />
          <stop offset="1" stopColor="#86161f" />
        </linearGradient>
        <linearGradient id="invite-bow-tail" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#b3242f" />
          <stop offset="1" stopColor="#7a111a" />
        </linearGradient>
      </defs>
      <path d="M114 74C106 100 92 128 74 160L88 152L98 166C112 136 120 104 122 78Z" fill="url(#invite-bow-tail)" />
      <path d="M126 74C134 100 148 128 166 160L152 152L142 166C128 136 120 104 118 78Z" fill="url(#invite-bow-tail)" />
      <path d="M118 64C100 40 60 8 34 22C10 35 22 72 60 80C82 85 104 76 118 68Z" fill="url(#invite-bow-satin)" />
      <path d="M116 66C98 56 70 44 54 50C44 55 50 66 66 70C84 74 102 71 116 68Z" fill="#7a111a" opacity="0.8" />
      <path d="M110 58C92 40 62 22 44 28C62 26 88 40 110 60Z" fill="#f2949a" opacity="0.55" />
      <path d="M122 64C140 40 180 8 206 22C230 35 218 72 180 80C158 85 136 76 122 68Z" fill="url(#invite-bow-satin)" />
      <path d="M124 66C142 56 170 44 186 50C196 55 190 66 174 70C156 74 138 71 124 68Z" fill="#7a111a" opacity="0.8" />
      <path d="M130 58C148 40 178 22 196 28C178 26 152 40 130 60Z" fill="#f2949a" opacity="0.55" />
      <rect x="105" y="51" width="30" height="27" rx="9" fill="#a51f2a" />
      <path d="M110 57C116 54 124 54 130 57" stroke="#ec7a82" strokeWidth="2.5" strokeLinecap="round" fill="none" opacity="0.8" />
    </svg>
  )
}

// A small version of the present for the corner note.
function MiniPresent() {
  return (
    <span className={styles.mini}>
      <span className={styles.miniBox}>
        <span className={styles.miniRibbonV} />
      </span>
      <span className={styles.miniLid}>
        <span className={styles.miniRibbonV} />
      </span>
      <span className={styles.miniBow} />
    </span>
  )
}
