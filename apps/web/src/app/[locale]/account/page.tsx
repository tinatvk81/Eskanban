import { notFound, redirect } from "next/navigation";
import { AccountProfileForm } from "@/components/AccountProfileForm";
import { ChangePasswordForm } from "@/components/ChangePasswordForm";
import { Topbar } from "@/components/Topbar";
import "@/styles/files.css";
import "@/styles/account.css";
import { isLocale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { getCurrentUser } from "@/lib/session";

/** Self-service account settings: edit your own name/email and change your password.
 * Every signed-in role can reach this page; the phone number (login id) stays read-only. */
export default async function AccountPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getMessages(locale);

  const current = await getCurrentUser();
  if (current.status === "unauthenticated") redirect(`/${locale}/login`);
  if (current.status === "unavailable") {
    return (
      <main className="container">
        <Topbar locale={locale} t={t} path="/account" />
        <p className="alert" role="alert">
          {t.errors.unavailable}
        </p>
      </main>
    );
  }
  if (current.data.user.must_change_password) redirect(`/${locale}/change-password`);

  const a = t.account;

  return (
    <main className="container account-page">
      <Topbar locale={locale} t={t} path="/account" />
      <h1>{a.title}</h1>
      <p className="page-intro">{a.intro}</p>

      <section className="account-section" aria-labelledby="account-profile-title">
        <h2 id="account-profile-title">{a.profileHeading}</h2>
        <p>{a.profileIntro}</p>
        <AccountProfileForm locale={locale} t={t} user={current.data.user} />
      </section>

      <section className="account-section" aria-labelledby="account-security-title">
        <h2 id="account-security-title">{a.securityHeading}</h2>
        <p>{a.securityIntro}</p>
        <ChangePasswordForm locale={locale} t={t} bare />
      </section>
    </main>
  );
}
