import { ArrowRight, ListChecks, Settings2 } from "lucide-react"
import { Link } from "react-router"
import { useTranslation } from "react-i18next"
import BaseScreen from "@/layouts/BaseScreen"

export default function Start() {
  const { t } = useTranslation()
  const destinations = [
    {
      title: t("start.listsTitle"),
      description: t("start.listsDescription"),
      href: "/app/lists",
      icon: ListChecks,
    },
    {
      title: t("start.settingsTitle"),
      description: t("start.settingsDescription"),
      href: "/app/settings",
      icon: Settings2,
    },
  ]

  return (
    <BaseScreen
      eyebrow={t("start.eyebrow")}
      title={t("start.title")}
      description={t("start.description")}
    >
      <div className="grid gap-4 md:grid-cols-2">
        {destinations.map((destination) => {
          const Icon = destination.icon
          return (
            <Link
              key={destination.href}
              to={destination.href}
              className="group flex min-h-44 flex-col justify-between rounded-2xl border bg-background p-5 transition-colors hover:border-primary/40 hover:bg-muted/40"
            >
              <span className="flex size-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
                <Icon className="size-5" />
              </span>
              <span>
                <span className="flex items-center justify-between gap-4 text-lg font-semibold">
                  {destination.title}
                  <ArrowRight className="size-4 text-muted-foreground transition-transform group-hover:translate-x-1 group-hover:text-foreground" />
                </span>
                <span className="mt-1 block text-sm text-muted-foreground">{destination.description}</span>
              </span>
            </Link>
          )
        })}
      </div>
    </BaseScreen>
  )
}