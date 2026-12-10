// Shared by the wish list page (server) and the intro film (client).

export const INTRO_SEEN_KEY = 'wishlist:intro'

// Runs before the page paints (inlined by app/wishlist/page.tsx), so a returning visitor never sees a
// flash of the intro and a first-time visitor never sees a flash of the list. It skips the film for
// reduced motion and data saver. ?intro=1 forces it, ?intro=0 skips it.
export const INTRO_BOOT = `(function(){var d=document.documentElement,s='skip';try{var q=new URLSearchParams(location.search).get('intro');var seen=sessionStorage.getItem('${INTRO_SEEN_KEY}')==='seen';var calm=matchMedia('(prefers-reduced-motion: reduce)').matches;var save=!!(navigator.connection&&navigator.connection.saveData);if(q==='1'||(q!=='0'&&!seen&&!calm&&!save))s='play'}catch(e){}d.setAttribute('data-wl-intro',s);if(s==='play')d.style.overflow='hidden'})();`

// The same decision for a client-side visit (a Next <Link> from the homepage), where the inline boot
// script doesn't run. WishlistIntro calls it before paint when the page has no decision yet.
export function bootIntroOnClient() {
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
