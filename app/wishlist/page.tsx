import type { Metadata } from 'next'
import WishlistPage from '@/components/wishlist/WishlistPage'
import { WISHLIST } from '@/content/wishlist'

// A page for family, shared by link. It stays out of search and the sitemap.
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
  return <WishlistPage />
}
