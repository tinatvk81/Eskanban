import Link from "next/link";
import { notFound } from "next/navigation";
import { CitiesCoverageMap } from "@/components/CitiesCoverageMap";
import { HeroImageCarousel } from "@/components/HeroImageCarousel";
import { Topbar } from "@/components/Topbar";
import { isLocale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import type { Metadata } from "next";

export const metadata: Metadata = {
  robots: {
    index: true,
    follow: true,
  },
};

const CITY_KEYS = ["mashhad", "tehran", "tabriz", "isfahan", "shiraz"] as const;
const ACTIVE_CITY = "mashhad" as const;

export default async function Home({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;

  if (!isLocale(locale)) notFound();

  const t = getMessages(locale);
  const m = t.marketing;

  return (
    <main className="marketing-page">
      <Topbar locale={locale} t={t} variant="marketing" />
      <div className="marketing-page__inner">
      <section className="hero">
        <HeroImageCarousel
          images={[
            "/images/marketing/hero1.png",
            "/images/marketing/hero2.png",
            "/images/marketing/hero3.png",
            "/images/marketing/hero4.jpg",
            "/images/marketing/hero5.png",
          ]}
        />

        <div className="hero__content">
          <span className="hero-tag">{m.hero.tag}</span>
          <h1>
            {m.hero.title}
            <br />
            <span className="accent">{m.hero.titleAccent}</span>
          </h1>
          <p>{m.hero.description}</p>
          <Link className="btn btn-primary" href={`/${locale}/login`}>
            {m.hero.cta}
          </Link>
        </div>
      </section>

      <section id="cities-coverage" className="cities-coverage">
        <CitiesCoverageMap activeCity={ACTIVE_CITY} cityLabels={m.cities.names} />

        <div>
          <span className="hero-tag">{m.cities.sectionLabel}</span>
          <h2>{m.cities.title}</h2>
          <p>{m.cities.subtitle}</p>

          <div className="cities-coverage__chips">
            {CITY_KEYS.map((key) => (
              <span
                key={key}
                className={`city-chip${key === ACTIVE_CITY ? " city-chip--active" : ""}`}
              >
                {m.cities.names[key]}
              </span>
            ))}
          </div>

          <p className="hint">{m.cities.activeHint}</p>
        </div>
      </section>

      <section id="partner-agencies">
        <h2>{m.partners.title}</h2>
        <p className="muted">{m.partners.subtitle}</p>

        <div className="partner-agencies__grid">
          {m.partners.names.map((name) => (
            <div key={name} className="partner-agency-card">
              {name}
            </div>
          ))}
        </div>
      </section>

      <footer className="marketing-footer">
        <div>
          <h3>{m.footer.contactHeading}</h3>
          <a href={`mailto:${m.footer.email}`}>{m.footer.email}</a>
        </div>

        <div>
          <h3>{m.footer.quickLinksHeading}</h3>
          <Link href={`/${locale}#cities-coverage`}>{m.nav.cities}</Link>
          <Link href={`/${locale}#partner-agencies`}>{m.nav.partners}</Link>
          <Link href={`/${locale}/login`}>{m.demoCta}</Link>
        </div>

        <div>
          <span className="brand">{t.brand}</span>
          <p className="muted">{m.footer.tagline}</p>
          <p className="muted">{m.footer.copyright}</p>
        </div>
      </footer>
      </div>
    </main>
  );
}