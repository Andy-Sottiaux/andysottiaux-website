import ControlAuthProvider from '@/components/ControlAuthProvider'
import CompactPortfolio from '@/components/CompactPortfolio'
import WishlistPopup from '@/components/site/WishlistPopup'
import { probeInitialHealth } from '@/lib/initialBoardHealth'
import { IM_Fell_English } from 'next/font/google'

// The Christmas invitation uses the list page's letterpress serif.
const fell = IM_Fell_English({
  weight: '400',
  style: ['normal', 'italic'],
  subsets: ['latin'],
  display: 'swap',
  variable: '--font-fell',
})

export const revalidate = 15

export default async function Home() {
  const initialHealthPoll = await probeInitialHealth()
  return (
    <ControlAuthProvider>
      <CompactPortfolio initialHealthPoll={initialHealthPoll} />
      <div className={fell.variable}>
        <WishlistPopup />
      </div>
    </ControlAuthProvider>
  )
}
