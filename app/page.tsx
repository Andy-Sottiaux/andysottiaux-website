import ControlAuthProvider from '@/components/ControlAuthProvider'
import CompactPortfolio from '@/components/CompactPortfolio'
import WishlistPopup from '@/components/site/WishlistPopup'
import { probeInitialHealth } from '@/lib/initialBoardHealth'

export const revalidate = 15

export default async function Home() {
  const initialHealthPoll = await probeInitialHealth()
  return (
    <ControlAuthProvider>
      <CompactPortfolio initialHealthPoll={initialHealthPoll} />
      <WishlistPopup />
    </ControlAuthProvider>
  )
}
