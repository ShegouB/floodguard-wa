"use client";

import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { translations, Locale, Translations } from "./i18n";

type LanguageContextValue = {
  locale: Locale;
  t: Translations;
  toggleLocale: () => void;
};

const LanguageContext = createContext<LanguageContextValue | null>(null);

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>("fr"); // FR default — primary audience is Cotonou

  useEffect(() => {
    const saved = window.localStorage.getItem("floodguard-locale");
    if (saved === "en" || saved === "fr") setLocale(saved);
  }, []);

  const toggleLocale = () => {
    const next: Locale = locale === "fr" ? "en" : "fr";
    setLocale(next);
    window.localStorage.setItem("floodguard-locale", next);
  };

  return (
    <LanguageContext.Provider value={{ locale, t: translations[locale], toggleLocale }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error("useLanguage must be used within LanguageProvider");
  return ctx;
}
