'use client'

import Image from 'next/image'
import { ArrowUpRight, Check, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import type { WishlistItem } from '@/content/wishlist'
import styles from './buyer.module.css'

// The two moments the list asks a shopper to mark a gift, so nobody doubles up.
//
// BuySheet: before they buy. Tapping a store link asks "Getting this for Andy?" first. "Yes" marks it
// and then sends them to the store; "Just looking" goes straight there.
// BoughtNudge: after. Someone who was "just looking" is asked "Did you get it?" when they come back.
//
// Nothing here reads the marks until a shopper answers yes, so Andy browsing his own list never learns
// what is taken.

export type SheetStage = 'ask' | 'saving' | 'mine' | 'taken' | 'error'
export type NudgeStage = 'ask' | 'saving' | 'done' | 'taken' | 'error'

function Thumb({ item, size }: { item: WishlistItem; size: number }) {
  if (!item.image) return null
  return (
    <span className={styles.thumb} style={{ width: size, height: size }} aria-hidden="true">
      <Image
        src={item.image.src}
        alt=""
        fill
        sizes={`${size}px`}
        style={{ objectFit: item.image.fit ?? 'cover', objectPosition: item.image.position ?? 'center' }}
      />
    </span>
  )
}

export function BuySheet({
  item,
  stage,
  onYes,
  onJustLooking,
  onUndo,
  onClose,
}: {
  item: WishlistItem
  stage: SheetStage
  onYes: () => void
  onJustLooking: () => void
  onUndo: () => void
  onClose: () => void
}) {
  const panel = useRef<HTMLDivElement>(null)

  // Focus the first choice whenever the sheet changes stage, keep Tab inside, close on Escape.
  useEffect(() => {
    const root = panel.current
    if (!root) return
    const focusable = () =>
      Array.from(root.querySelectorAll<HTMLElement>('button:not([disabled]), a[href]')).filter(
        (el) => !el.hasAttribute('data-close'),
      )
    focusable()[0]?.focus({ preventScroll: true })
  }, [stage])

  useEffect(() => {
    const returnTo = document.activeElement as HTMLElement | null
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        onClose()
        return
      }
      if (event.key !== 'Tab' || !panel.current) return
      const all = Array.from(panel.current.querySelectorAll<HTMLElement>('button:not([disabled]), a[href]'))
      if (all.length === 0) return
      const first = all[0]
      const last = all[all.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      if (returnTo && document.contains(returnTo)) returnTo.focus({ preventScroll: true })
    }
  }, [onClose])

  const label = `${item.brand} ${item.name}`

  return (
    <div className={styles.sheetLayer}>
      <div className={styles.backdrop} onClick={onClose} aria-hidden="true" />
      <div
        ref={panel}
        className={styles.sheet}
        role="dialog"
        aria-modal="true"
        aria-labelledby="buy-sheet-title"
        aria-describedby="buy-sheet-text"
        data-stage={stage}
      >
        <span className={styles.hole} aria-hidden="true" />
        <button type="button" className={styles.close} onClick={onClose} aria-label="Close" data-close>
          <X size={18} aria-hidden="true" />
        </button>

        <div className={styles.head}>
          <Thumb item={item} size={76} />
          <div>
            <p className={styles.itemBrand}>{item.brand}</p>
            <p className={styles.itemName}>{item.name}</p>
            {item.size && <p className={styles.itemMeta}>{item.size}</p>}
          </div>
        </div>

        {(stage === 'ask' || stage === 'saving') && (
          <>
            <h2 id="buy-sheet-title" className={styles.title}>
              Getting this for Andy?
            </h2>
            <p id="buy-sheet-text" className={styles.text}>
              Mark it now so nobody else buys the same thing. Andy won’t see it.
            </p>
            <div className={styles.buttons}>
              <button type="button" className={styles.primary} onClick={onYes} disabled={stage === 'saving'}>
                {stage === 'saving' ? 'Marking it…' : 'Yes, I’m getting it'}
              </button>
              <button type="button" className={styles.secondary} onClick={onJustLooking}>
                Just looking
                <ArrowUpRight size={16} aria-hidden="true" />
              </button>
            </div>
            <p className={styles.fine}>Andy: tap “Just looking.”</p>
          </>
        )}

        {stage === 'mine' && (
          <>
            <h2 id="buy-sheet-title" className={styles.title}>
              <Check className={styles.titleIcon} size={22} aria-hidden="true" />
              It’s yours
            </h2>
            <p id="buy-sheet-text" className={styles.text} role="status">
              Marked as bought, so nobody doubles up. Andy can’t see it.
            </p>
            <div className={styles.buttons}>
              <a className={styles.primary} href={item.href} target="_blank" rel="noopener noreferrer" onClick={onClose}>
                Continue to {item.store}
                <ArrowUpRight size={16} aria-hidden="true" />
              </a>
              <button type="button" className={styles.textButton} onClick={onUndo} aria-label={`Undo: ${label} is not bought`}>
                Changed my mind, undo
              </button>
            </div>
          </>
        )}

        {stage === 'taken' && (
          <>
            <h2 id="buy-sheet-title" className={styles.title}>
              Someone’s already getting this
            </h2>
            <p id="buy-sheet-text" className={styles.text} role="status">
              Another shopper marked it first. Pick something else so Andy doesn’t get two.
            </p>
            <div className={styles.buttons}>
              <button type="button" className={styles.primary} onClick={onClose}>
                Pick something else
              </button>
              <a className={styles.textButton} href={item.href} target="_blank" rel="noopener noreferrer" onClick={onClose}>
                Open it anyway
              </a>
            </div>
          </>
        )}

        {stage === 'error' && (
          <>
            <h2 id="buy-sheet-title" className={styles.title}>
              That didn’t save
            </h2>
            <p id="buy-sheet-text" className={styles.text} role="status">
              Check your connection and try again, or mark it when you come back.
            </p>
            <div className={styles.buttons}>
              <button type="button" className={styles.primary} onClick={onYes}>
                Try again
              </button>
              <button type="button" className={styles.secondary} onClick={onJustLooking}>
                Open {item.store}
                <ArrowUpRight size={16} aria-hidden="true" />
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

export function BoughtNudge({
  item,
  stage,
  onYes,
  onNotYet,
}: {
  item: WishlistItem
  stage: NudgeStage
  onYes: () => void
  onNotYet: () => void
}) {
  return (
    <aside className={styles.nudge} aria-label="Did you get it?" data-stage={stage}>
      <Thumb item={item} size={56} />
      <div className={styles.nudgeBody}>
        {(stage === 'ask' || stage === 'saving') && (
          <>
            <p className={styles.nudgeTitle}>
              Did you get the {item.brand} {item.name}?
            </p>
            <p className={styles.nudgeText}>Mark it so nobody doubles up. Andy won’t see it.</p>
            <div className={styles.nudgeButtons}>
              <button type="button" className={styles.primarySmall} onClick={onYes} disabled={stage === 'saving'}>
                {stage === 'saving' ? 'Marking…' : 'Yes, I got it'}
              </button>
              <button type="button" className={styles.textButtonSmall} onClick={onNotYet}>
                Not yet
              </button>
            </div>
          </>
        )}
        {stage === 'done' && (
          <p className={styles.nudgeTitle} role="status">
            <Check size={16} aria-hidden="true" /> Marked. Thank you!
          </p>
        )}
        {stage === 'taken' && (
          <>
            <p className={styles.nudgeTitle} role="status">
              Someone else marked this one first
            </p>
            <p className={styles.nudgeText}>If you’ve bought it too, check with family so Andy doesn’t get two.</p>
          </>
        )}
        {stage === 'error' && (
          <>
            <p className={styles.nudgeTitle} role="status">
              That didn’t save
            </p>
            <div className={styles.nudgeButtons}>
              <button type="button" className={styles.primarySmall} onClick={onYes}>
                Try again
              </button>
            </div>
          </>
        )}
      </div>
      <button type="button" className={styles.nudgeClose} onClick={onNotYet} aria-label="Close">
        <X size={16} aria-hidden="true" />
      </button>
    </aside>
  )
}
