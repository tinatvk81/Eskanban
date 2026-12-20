"use client";

import { useEffect, useState } from "react";

type Props = {
  images: string[];
  intervalMs?: number;
};

export function HeroImageCarousel({ images, intervalMs = 6000 }: Props) {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (images.length <= 1) return;

    const timer = setInterval(() => {
      setIndex((current) => (current + 1) % images.length);
    }, intervalMs);

    return () => clearInterval(timer);
  }, [images.length, intervalMs]);

  const goTo = (next: number) => {
    setIndex(((next % images.length) + images.length) % images.length);
  };

  return (
    <div className="hero__carousel" aria-hidden="true">
      {images.map((src, i) => (
        <img
          key={src}
          src={src}
          alt=""
          className={`hero__slide${i === index ? " hero__slide--active" : ""}`}
          // first image must paint immediately; the rest can wait
          loading={i === 0 ? "eager" : "lazy"}
          // @ts-expect-error -- fetchPriority is valid HTML but not yet in React's TS types
          fetchpriority={i === 0 ? "high" : "low"}
          decoding={i === 0 ? "sync" : "async"}
        />
      ))}

      <div className="hero__overlay" />

      {images.length > 1 && (
        <>
          <button
            type="button"
            className="hero__arrow hero__arrow--prev"
            onClick={() => goTo(index - 1)}
            aria-label="تصویر قبلی"
          >
            ‹
          </button>
          <button
            type="button"
            className="hero__arrow hero__arrow--next"
            onClick={() => goTo(index + 1)}
            aria-label="تصویر بعدی"
          >
            ›
          </button>
        </>
      )}
    </div>
  );
}