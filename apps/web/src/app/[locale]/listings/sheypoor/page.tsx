import { notFound, redirect } from "next/navigation";
import { isLocale } from "@/i18n/config";

export default async function SheypoorListingsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();

  redirect(
    `/${locale}/listings/collected?source=sheypoor&seller_type=private_person&posted_after=2026-11-20`,
  );
}
