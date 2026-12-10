// Andy's gift list. Add an item here and it shows up on /wishlist.
// `id` is what the "bought" marks are stored under, so never reuse or rename
// one after the list has been shared.

export type WishlistItem = {
  id: string
  brand: string
  name: string
  /** Color or pattern, as the store names it. */
  detail: string
  /** Exactly what to pick on the store page. Leave out when there is nothing to pick. */
  size?: string
  /** Only set when read from the store page, or for Amazon from camelcamelcamel's tracker. */
  price?: string
  store: string
  href: string
  image?: {
    src: string
    alt: string
    /** `contain` keeps the whole product visible on the light tile. */
    fit?: 'cover' | 'contain'
    position?: string
  }
  note?: string
}

/** Set once a browser has seen the homepage invitation to the list. A new name from the small
 *  corner note it replaced, so browsers that saw that note still get the invitation once. */
export const WISHLIST_POPUP_SEEN_KEY = 'wishlist:christmas-2026:invite-seen'
/** Set once a visitor closes the small corner note that stays after the invitation. */
export const WISHLIST_DOCK_HIDDEN_KEY = 'wishlist:christmas-2026:dock-hidden'

export const WISHLIST = {
  id: 'christmas-2026',
  title: "Andy's Christmas list",
  season: 'Christmas 2026',
  updated: 'December 9, 2026',
  /** The homepage note about the list stops showing after Christmas (Dallas time). */
  popupUntil: '2026-12-27T06:00:00Z',
  items: [
    {
      id: 'mizzen-thistle-windowpane',
      brand: 'Mizzen+Main',
      name: 'Leeward Dress Shirt',
      detail: 'Thistle Griffin Windowpane',
      size: 'Medium, trim fit, regular length',
      price: '$158',
      store: 'Mizzen+Main',
      href: 'https://www.mizzenandmain.com/products/thistle-griffin-windowpane-leeward-long-sleeve-dress-shirt',
      image: {
        src: '/wishlist/mizzen-thistle-windowpane.jpg',
        alt: 'Folded dress shirt in a pale pink windowpane check',
      },
    },
    {
      id: 'mizzen-hemlock-check',
      brand: 'Mizzen+Main',
      name: 'Leeward Dress Shirt',
      detail: 'Hemlock Straton Check',
      size: 'Medium, trim fit, regular length',
      price: '$158',
      store: 'Mizzen+Main',
      href: 'https://www.mizzenandmain.com/products/hemlock-straton-check-leeward-long-sleeve-dress-shirt',
      image: {
        src: '/wishlist/mizzen-hemlock-check.jpg',
        alt: 'Folded dress shirt in a muted grey-green check',
      },
    },
    {
      id: 'buck-mason-seafarer-rugby',
      brand: 'Buck Mason',
      name: 'Seafarer Cotton Rugby Polo',
      detail: 'India Ink',
      size: 'Medium',
      price: '$198',
      store: 'Buck Mason',
      href: 'https://www.buckmason.com/products/india-ink-seafarer-cotton-rugby-polo?variant=42274772058195',
      image: {
        src: '/wishlist/buck-mason-seafarer-rugby.jpg',
        alt: 'Dark long-sleeve knit rugby polo with a three-button placket',
        position: 'center 18%',
      },
    },
    {
      // The id says charcoal, but Andy picked Medium Grey on 9 Dec. Ids never change once shared.
      id: 'ck-dress-pants-charcoal',
      brand: 'Calvin Klein',
      name: 'Slim Fit Dress Pants',
      detail: 'Medium Grey',
      size: '32W x 30L',
      price: '$50',
      store: 'Amazon',
      href: 'https://www.amazon.com/dp/B01MUBVYZ2?th=1&psc=1',
      image: {
        src: '/wishlist/calvin-klein-dress-pants-medium-grey.jpg',
        alt: 'Slim grey dress pants worn with a lavender shirt and dark loafers',
      },
    },
    {
      id: 'ua-tech-golf-polo-white',
      brand: 'Under Armour',
      name: 'Tech Golf Polo',
      detail: 'White / Graphite',
      size: 'Medium',
      price: '$28.11',
      store: 'Amazon',
      href: 'https://www.amazon.com/dp/B01GH5GM5S?th=1&psc=1',
      image: {
        src: '/wishlist/under-armour-tech-polo.jpg',
        alt: 'White short-sleeve golf polo with a small grey logo',
        position: 'center 12%',
      },
    },
    {
      id: 'asics-5-panel-cap',
      brand: 'ASICS',
      name: 'Performance Running 5 Panel Cap',
      detail: 'Performance Black',
      size: 'L/XL',
      price: '$40',
      store: 'ASICS',
      href: 'https://www.asics.com/us/en-us/performance-running-5-panel-cap/p/ANA_3013B331-001.html',
      image: {
        src: '/wishlist/asics-5-panel-cap.jpg',
        alt: 'Black five-panel running cap with a white outline logo',
      },
    },
    {
      id: 'dewalt-flextorq-40',
      brand: 'DEWALT',
      name: 'FlexTorq Impact Driver Bit Set',
      detail: '40 pieces, model DWA2T40IR',
      price: '$19.89',
      store: 'Amazon',
      href: 'https://www.amazon.com/dp/B00GMXFK3G',
      image: {
        src: '/wishlist/dewalt-flextorq-40pc.jpg',
        alt: 'Open yellow and black case holding forty screwdriver bits',
        fit: 'contain',
      },
    },
    {
      id: 'wyze-bulb-cam-pan-color',
      brand: 'Wyze',
      name: 'Bulb Cam Pan Color',
      detail: 'Light bulb security camera, 1-pack',
      price: '$99.98',
      store: 'Wyze',
      href: 'https://www.wyze.com/products/wyze-bulb-cam-pan-color',
      image: {
        src: '/wishlist/wyze-bulb-cam-pan-color.jpg',
        alt: 'White pan-and-tilt camera hanging below a color light bulb',
        fit: 'contain',
      },
    },
    {
      id: 'amazon-basics-ratcheting-screwdriver-73',
      brand: 'Amazon Basics',
      name: 'Ratcheting Screwdriver and Precision Bit Set',
      detail: '73 pieces with a carry case, black and red',
      price: '$25.12',
      store: 'Amazon',
      href: 'https://www.amazon.com/dp/B07V4TFWFZ?th=1',
      image: {
        src: '/wishlist/amazon-basics-ratcheting-screwdriver-73pc.jpg',
        alt: 'Red and black ratcheting screwdriver with sockets and rows of precision bits',
        fit: 'contain',
      },
    },
    {
      id: 'lululemon-logo-sport-polo',
      brand: 'lululemon',
      name: 'Logo Sport Polo Short Sleeve',
      detail: 'Croc Dot WP Vapor Multi',
      size: 'Medium',
      price: '$98',
      store: 'lululemon',
      href: 'https://shop.lululemon.com/p/snap-front-perform-ss-polo-shirt/bteulbs82r?color=81754&sz=m',
      image: {
        src: '/wishlist/lululemon-logo-sport-polo.jpg',
        alt: 'Light grey short-sleeve polo with a small logo on the chest',
        position: 'center 22%',
      },
    },
    {
      id: 'taylormade-milled-grind-wedge-60',
      brand: 'TaylorMade',
      name: 'Milled Grind Wedge',
      detail: 'Chrome, standard bounce, steel shaft',
      size: '60° loft, 10° bounce, right-handed',
      price: '$129.99',
      store: 'Amazon',
      href: 'https://www.amazon.com/dp/B0DNTRJK5R?th=1',
      image: {
        src: '/wishlist/taylormade-milled-grind-wedge-60.jpg',
        alt: 'Chrome TaylorMade wedge stamped 60',
        fit: 'contain',
      },
    },
  ] satisfies WishlistItem[],
}
