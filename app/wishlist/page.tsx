import type { Metadata } from 'next'
import { IM_Fell_English } from 'next/font/google'
import WishlistPage from '@/components/wishlist/WishlistPage'
import { INTRO_BOOT } from '@/components/wishlist/introBoot'
import { WISHLIST } from '@/content/wishlist'

// A page for family, shared by link. It stays out of search and the sitemap.

// Letterpress serif for the tags, like an old printed Christmas card.
const fell = IM_Fell_English({
  weight: '400',
  style: ['normal', 'italic'],
  subsets: ['latin'],
  display: 'swap',
  variable: '--font-fell',
})
export const metadata: Metadata = {
  title: 'Christmas List',
  description: 'Sizes, colors and links for Christmas 2026.',
  alternates: { canonical: '/wishlist' },
  robots: { index: false, follow: false },
  openGraph: {
    type: 'website',
    url: '/wishlist',
    siteName: 'Andy Sottiaux',
    title: WISHLIST.title,
    description: 'Sizes, colors and links for Christmas 2026.',
  },
}

export default function Wishlist() {
  return (
    <div className={fell.variable}>
      <script dangerouslySetInnerHTML={{ __html: INTRO_BOOT }} />
      <WishlistPage />
    </div>
  )
}
