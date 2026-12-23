import { FileQuestion, TriangleAlert } from 'lucide-react'
import { Button, Empty, LinkButton } from '../components/ui'

export const NotFound = () => (
  <Empty
    icon={FileQuestion}
    title="Sahifa topilmadi"
    text="Havola eskirgan yoki bu bo'lim sizning rolingiz uchun ochiq emas."
    action={<LinkButton to="/">Bosh sahifaga</LinkButton>}
  />
)

/** Yangi versiya chiqqanda eski bo'lak fayli topilmasligi mumkin, qayta yuklash buni tuzatadi. */
export function RouteError() {
  return (
    <Empty
      icon={TriangleAlert}
      title="Sahifani ochib bo'lmadi"
      text="Ilova yangilangan yoki aloqa uzilgan bo'lishi mumkin."
      action={<Button onClick={() => window.location.reload()}>Qayta yuklash</Button>}
    />
  )
}
