'use client'

import { ChevronsRight } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { bootIntroOnClient, INTRO_SEEN_KEY, pickIntroFilm } from './introBoot'
import styles from './intro.module.css'

// A short film before the list: Andy's dogs (or two polar bears) play hockey with a tiny present,
// and the last shot fills the screen with this page's wrapping paper, which fades into the page.
// introBoot.ts picks the film. Rendered in Blender (scripts/wishlist-intro). It plays once per visit,
// never for reduced motion or data saver, and gets out of the way if the video can't play.

const INTRO_DIR = '/wishlist/intro'
const FADE_MS = 700
const QUICK_MS = 300
const LEAD_S = 0.3 // start fading this long before the end, over the film's last held frame
const STALL_MS = 6000

type Phase = 'on' | 'leaving' | 'off'

export default function WishlistIntro({ replay = false }: { replay?: boolean }) {
  const video = useRef<HTMLVideoElement>(null)
  const finished = useRef(false)
  const [phase, setPhase] = useState<Phase>('on')
  const [ready, setReady] = useState(false)

  const finish = useCallback((quick = false) => {
    if (finished.current) return
    finished.current = true
    try {
      window.sessionStorage.setItem(INTRO_SEEN_KEY, 'seen')
    } catch {
      // Private browsing: it may play again next visit, which is fine.
    }
    const root = document.documentElement
    root.setAttribute('data-wl-intro', 'leaving') // the name tag starts its swing under the fade
    root.style.overflow = ''
    setPhase('leaving')
    window.setTimeout(
      () => {
        root.setAttribute('data-wl-intro', 'done')
        setPhase('off')
      },
      quick ? QUICK_MS : FADE_MS,
    )
  }, [])

  // Arriving by a client-side link, the boot script never ran: decide now, before the list paints.
  useLayoutEffect(() => {
    bootIntroOnClient()
  }, [])

  useEffect(() => {
    const root = document.documentElement
    if (replay) {
      root.setAttribute('data-wl-intro', 'play')
      root.style.overflow = 'hidden'
    }
    if (root.getAttribute('data-wl-intro') !== 'play') {
      setPhase('off')
      return
    }
    const v = video.current
    if (!v) return

    const portrait = window.matchMedia('(max-aspect-ratio: 1/1)').matches
    const h264 = v.canPlayType('video/mp4; codecs="avc1.640028"') !== ''
    v.muted = true
    v.src = `${INTRO_DIR}/${pickIntroFilm()}-${portrait ? 'portrait' : 'landscape'}.${h264 ? 'mp4' : 'webm'}`

    let frame = 0
    const watch = () => {
      if (v.duration && v.duration - v.currentTime <= LEAD_S) {
        finish()
        return
      }
      frame = window.requestAnimationFrame(watch)
    }
    const onPlaying = () => {
      setReady(true)
      window.cancelAnimationFrame(frame)
      frame = window.requestAnimationFrame(watch)
    }
    const onEnded = () => finish()
    const onError = () => finish(true)
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') finish(true)
    }
    v.addEventListener('playing', onPlaying)
    v.addEventListener('ended', onEnded)
    v.addEventListener('error', onError)
    window.addEventListener('keydown', onKey)
    // A slow connection or a blocked autoplay (iOS Low Power Mode) shouldn't hold the list hostage.
    const stall = window.setTimeout(() => {
      if (v.currentTime === 0) finish(true)
    }, STALL_MS)
    v.play().catch(() => finish(true))

    return () => {
      window.cancelAnimationFrame(frame)
      window.clearTimeout(stall)
      v.removeEventListener('playing', onPlaying)
      v.removeEventListener('ended', onEnded)
      v.removeEventListener('error', onError)
      window.removeEventListener('keydown', onKey)
    }
  }, [replay, finish])

  if (phase === 'off') return null

  return (
    <div className={styles.intro} data-leaving={phase === 'leaving' ? 'true' : undefined}>
      <video
        ref={video}
        className={styles.film}
        data-ready={ready ? 'true' : undefined}
        muted
        playsInline
        preload="auto"
        aria-hidden="true"
        tabIndex={-1}
      />
      <button type="button" className={styles.skip} onClick={() => finish(true)}>
        Skip intro
        <ChevronsRight aria-hidden="true" size={16} />
      </button>
    </div>
  )
}
