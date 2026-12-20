import { notFound, redirect } from "next/navigation";
import { SettingsPageBody } from "@/components/SettingsPageBody";
import { Topbar } from "@/components/Topbar";
import "@/styles/files.css";
import { isLocale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { getCurrentUser } from "@/lib/session";

export default async function SettingsPage({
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
        <Topbar locale={locale} t={t} path="/settings" />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }

  if (current.data.user.must_change_password) {
    redirect(`/${locale}/change-password`);
  }

  return (
    <main className="container files-page">
      <Topbar locale={locale} t={t} path="/settings" user={current.data.user} />
      <h1>{t.settings.title}</h1>
      <SettingsPageBody locale={locale} t={t} path="/settings" user={current.data.user} agency={current.data.agency} />
    </main>
  );
}
