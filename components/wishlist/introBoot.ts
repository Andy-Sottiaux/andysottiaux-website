// Shared by the wish list page (server) and the intro film (client).

export const INTRO_SEEN_KEY = 'wishlist:intro'
export const INTRO_FILM_KEY = 'wishlist:film'

// The intro films in public/wishlist/intro. Each ships <name>-{portrait,landscape}.{mp4,webm,jpg}.
export const INTRO_FILMS = ['bear-hockey', 'dog-hockey'] as const
export type IntroFilm = (typeof INTRO_FILMS)[number]

// The film the list opens with: one of INTRO_FILMS, or 'random' for a pick per visit (kept for the
// visit). ?film=<name> overrides it.
export const INTRO_FILM_CHOICE: IntroFilm | 'random' = 'dog-hockey'

// Runs before the page paints (inlined by app/wishlist/page.tsx), so a returning visitor never sees a
// flash of the intro and a first-time visitor never sees a flash of the list. It skips the film for
// reduced motion and data saver. ?intro=1 forces it, ?intro=0 skips it. It also picks the film, so the
// poster behind the video matches it from the first paint.
export const INTRO_BOOT = `(function(){var d=document.documentElement,s='skip',F=${JSON.stringify(INTRO_FILMS)},c='${INTRO_FILM_CHOICE}',f=c==='random'?F[0]:c;try{var w=new URLSearchParams(location.search).get('film'),k=sessionStorage.getItem('${INTRO_FILM_KEY}');if(F.indexOf(w)>=0)f=w;else if(c==='random')f=F.indexOf(k)>=0?k:F[Math.floor(Math.random()*F.length)];sessionStorage.setItem('${INTRO_FILM_KEY}',f)}catch(e){}d.setAttribute('data-wl-film',f);try{var q=new URLSearchParams(location.search).get('intro');var seen=sessionStorage.getItem('${INTRO_SEEN_KEY}')==='seen';var calm=matchMedia('(prefers-reduced-motion: reduce)').matches;var save=!!(navigator.connection&&navigator.connection.saveData);if(q==='1'||(q!=='0'&&!seen&&!calm&&!save))s='play'}catch(e){}d.setAttribute('data-wl-intro',s);if(s==='play')d.style.overflow='hidden'})();`

function isFilm(name: string | null): name is IntroFilm {
  return (INTRO_FILMS as readonly string[]).includes(name ?? '')
}

// The same pick on the client: the list's intro and a client-side visit.
export function pickIntroFilm(): IntroFilm {
  const root = document.documentElement
  const decided = root.getAttribute('data-wl-film')
  if (isFilm(decided)) return decided
  let film: IntroFilm = INTRO_FILM_CHOICE === 'random' ? INTRO_FILMS[0] : INTRO_FILM_CHOICE
  try {
    const asked = new URLSearchParams(window.location.search).get('film')
    const kept = window.sessionStorage.getItem(INTRO_FILM_KEY)
    if (isFilm(asked)) film = asked
    else if (INTRO_FILM_CHOICE === 'random') {
      film = isFilm(kept) ? kept : INTRO_FILMS[Math.floor(Math.random() * INTRO_FILMS.length)]
    }
    window.sessionStorage.setItem(INTRO_FILM_KEY, film)
  } catch {
    // No storage: this page still shows one film throughout.
  }
  root.setAttribute('data-wl-film', film)
  return film
}

// The same decision for a client-side visit (a Next <Link> from the homepage), where the inline boot
// script doesn't run. WishlistIntro calls it before paint when the page has no decision yet.
export function bootIntroOnClient() {
  pickIntroFilm()
  const root = document.documentElement
  if (root.hasAttribute('data-wl-intro')) return
  let state = 'skip'
  try {
    const q = new URLSearchParams(window.location.search).get('intro')
    const seen = window.sessionStorage.getItem(INTRO_SEEN_KEY) === 'seen'
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const save = Boolean((navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData)
    if (q === '1' || (q !== '0' && !seen && !calm && !save)) state = 'play'
  } catch {
    // Keep 'skip'.
  }
  root.setAttribute('data-wl-intro', state)
  if (state === 'play') root.style.overflow = 'hidden'
}
