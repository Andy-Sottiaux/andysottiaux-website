'use client'

import Link from 'next/link'
import { Gift, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { WISHLIST, WISHLIST_POPUP_SEEN_KEY } from '@/content/wishlist'
import styles from './wishlistPopup.module.css'

// A one-time note on the homepage that the Christmas list is up. Each browser
// sees it once, a moment after the page loads, until Christmas is over. The
// "Christmas list" button on the identity tile stays for later visits.

const SHOW_AFTER_MS = 1200

export default function WishlistPopup() {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (Date.now() > Date.parse(WISHLIST.popupUntil)) return
    try {
      if (window.localStorage.getItem(WISHLIST_POPUP_SEEN_KEY)) return
    } catch {
      // No storage (private browsing): skip the note rather than show it on every visit.
      return
    }
    const timer = window.setTimeout(() => {
      setOpen(true)
      try {
        window.localStorage.setItem(WISHLIST_POPUP_SEEN_KEY, '1')
      } catch {
        // Nothing to remember it in. It still closes for this visit.
      }
    }, SHOW_AFTER_MS)
    return () => window.clearTimeout(timer)
  }, [])

  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  if (!open) return null

  return (
    <div className={styles.popup} role="dialog" aria-modal="false" aria-labelledby="wishlist-popup-title">
      <span className={styles.ribbon} aria-hidden="true" />
      <span className={styles.icon} aria-hidden="true">
        <Gift size={20} strokeWidth={2.25} />
      </span>
      <div className={styles.body}>
        <p id="wishlist-popup-title" className={styles.title}>
          My Christmas list is up
        </p>
        <p className={styles.text}>Shopping for me? Sizes and links are all on it.</p>
        <div className={styles.actions}>
          <Link href="/wishlist" className={styles.primary} onClick={() => setOpen(false)}>
            See the list
          </Link>
          <button type="button" className={styles.quiet} onClick={() => setOpen(false)}>
            Not now
          </button>
        </div>
      </div>
      <button type="button" className={styles.close} onClick={() => setOpen(false)} aria-label="Close">
        <X size={16} aria-hidden="true" />
      </button>
    </div>
  )
}
