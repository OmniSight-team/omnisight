"use client";

import { useEffect, useState } from "react";

import {
  type CameraDomain,
  type ForecastingSetting,
  SETTING_LABELS,
  getForecastingSettings,
} from "@/lib/api-client";

// setting -> whether the model forecasts for it (OMNI-1106), from the forecasting
// service's own list. null while loading, or when the list could not be read: the
// "search only" mark is then left out rather than guessed.
export type Forecasting = Map<CameraDomain, ForecastingSetting> | null;

export function useForecasting(): Forecasting {
  const [forecasting, setForecasting] = useState<Forecasting>(null);
  useEffect(() => {
    getForecastingSettings()
      .then((rows) => setForecasting(new Map(rows.map((r) => [r.domain, r]))))
      .catch(() => setForecasting(null));
  }, []);
  return forecasting;
}

export function searchOnly(forecasting: Forecasting, domain: CameraDomain | null): boolean {
  return domain !== null && forecasting !== null && forecasting.get(domain)?.forecasting === false;
}

export const SEARCH_ONLY_TEXT = "Search only, no forecasting";

export function SearchOnlyMark({ className = "" }: { className?: string }) {
  return (
    <span
      title="This setting has no forecasting model: its footage is searched, but no event is forecast."
      className={`inline-flex items-center whitespace-nowrap rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700 ring-1 ring-inset ring-amber-200 dark:bg-amber-950/40 dark:text-amber-400 dark:ring-amber-900 ${className}`}
    >
      {SEARCH_ONLY_TEXT}
    </span>
  );
}

// The setting's name, and the mark when the model does not forecast for it.
export function SettingBadge({ domain, forecasting }: { domain: CameraDomain; forecasting: Forecasting }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <span className="inline-flex items-center rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
        {SETTING_LABELS[domain]}
      </span>
      {searchOnly(forecasting, domain) && <SearchOnlyMark />}
    </span>
  );
}
