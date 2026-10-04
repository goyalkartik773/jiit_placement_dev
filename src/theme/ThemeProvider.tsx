import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

/**
 * Appearance — light / system / dark.
 *
 * Three decisions live here and nowhere else:
 *
 *   1. THE PREFERENCE IS THE ONLY PERSISTED THING. The resolved theme is
 *      derived from it every time, so a user who picks "system" keeps
 *      following the system after an OS change instead of being frozen on
 *      whatever the machine happened to be set to when they clicked.
 *
 *   2. THE ATTRIBUTE IS ON <html>. `data-theme="light|dark"` is what
 *      `_tokens.scss`, `_ui.scss` and the notices palette key off, so one
 *      attribute swap restyles every screen — components never read this
 *      context to decide their own colours.
 *
 *   3. THERE IS NO FIRST-PAINT FLASH. `index.html` runs the same resolution
 *      inline, before the module graph exists, and writes the attribute
 *      there. This provider only re-asserts it (and stays correct if the
 *      storage event arrives from another tab).
 *
 * `color-scheme` is written alongside the attribute: without it the UA keeps
 * painting scrollbars, form controls and the canvas in the light scheme, so a
 * dark page reads as light-chrome-wrapped.
 */

export type ThemePreference = 'light' | 'system' | 'dark';
export type ResolvedTheme = 'light' | 'dark';

export const THEME_STORAGE_KEY = 'jiit-placement-theme';

const PREFERENCES: readonly ThemePreference[] = ['light', 'system', 'dark'];

function isPreference(value: unknown): value is ThemePreference {
  return value === 'light' || value === 'system' || value === 'dark';
}

/** Never throws — a corrupt or unavailable store falls back to `system`. */
export function readStoredPreference(): ThemePreference {
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isPreference(raw) ? raw : 'system';
  } catch {
    return 'system';
  }
}

function systemTheme(): ResolvedTheme {
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function resolve(preference: ThemePreference): ResolvedTheme {
  return preference === 'system' ? systemTheme() : preference;
}

/** Apply the resolved theme to the document. Idempotent. */
function applyTheme(resolved: ResolvedTheme): void {
  const root = document.documentElement;
  root.dataset.theme = resolved;
  root.style.colorScheme = resolved;
}

interface ThemeContextValue {
  /** What the user chose: `light | system | dark`. */
  preference: ThemePreference;
  /** What is actually painted right now: `light | dark`. */
  resolved: ResolvedTheme;
  setPreference: (preference: ThemePreference) => void;
  /** Cycle light → dark → light. `system` is reached only by explicit pick. */
  toggle: () => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [preference, setPreferenceState] = useState<ThemePreference>(readStoredPreference);
  const [resolved, setResolved] = useState<ResolvedTheme>(() => resolve(preference));

  // Preference → document.
  useEffect(() => {
    const next = resolve(preference);
    setResolved(next);
    applyTheme(next);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, preference);
    } catch {
      // Private mode / quota — the theme still applies for this session.
    }
  }, [preference]);

  // Follow the OS while — and only while — the preference is `system`.
  useEffect(() => {
    if (preference !== 'system') return undefined;
    const query = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = () => {
      const next: ResolvedTheme = query.matches ? 'dark' : 'light';
      setResolved(next);
      applyTheme(next);
    };
    query.addEventListener('change', onChange);
    return () => query.removeEventListener('change', onChange);
  }, [preference]);

  const setPreference = useCallback((next: ThemePreference) => {
    setPreferenceState(PREFERENCES.includes(next) ? next : 'system');
  }, []);

  const toggle = useCallback(() => {
    setPreferenceState((current) => (resolve(current) === 'dark' ? 'light' : 'dark'));
  }, []);

  const value = useMemo<ThemeContextValue>(
    () => ({ preference, resolved, setPreference, toggle }),
    [preference, resolved, setPreference, toggle],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) throw new Error('useTheme must be used inside <ThemeProvider>');
  return context;
}
