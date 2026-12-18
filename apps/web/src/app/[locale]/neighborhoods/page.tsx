import { notFound, redirect } from "next/navigation";
import { NeighborhoodPreferences } from "@/components/NeighborhoodPreferences";
import { AgencyNeighborhoodExclusions } from "@/components/AgencyNeighborhoodExclusions";
import { Topbar } from "@/components/Topbar";
import "@/styles/files.css";
import { isLocale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { getCurrentUser } from "@/lib/session";

export default async function NeighborhoodsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;

  if (!isLocale(locale)) notFound();

  const t = getMessages(locale);
  const current = await getCurrentUser();

  if (current.status === "unauthenticated") {
    redirect(`/${locale}/login`);
  }

  if (current.status === "unavailable") {
    return (
      <main className="container files-page">
        <Topbar locale={locale} t={t} path="/neighborhoods" />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }

  if (current.data.user.must_change_password) {
    redirect(`/${locale}/change-password`);
  }

  return (
    <main className="container files-page">
            <Topbar locale={locale} t={t} path="/neighborhoods" user={current.data.user} />
            <h1>{t.neighborhoodPreferences.title}</h1>
      <p className="page-intro">{t.neighborhoodPreferences.intro}</p>
      <NeighborhoodPreferences messages={t.neighborhoodPreferences} />
      {current.data.user.role === "manager" ? (
        <AgencyNeighborhoodExclusions messages={t.agencyNeighborhoodExclusions} />
      ) : null}
    </main>
  );
}
