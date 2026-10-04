import { Icon, type IconName } from '../components/common/Icon/Icon';
import { useTheme, type ThemePreference } from './ThemeProvider';
import './ThemeToggle.scss';

/**
 * Appearance selector — Light · System · Dark.
 *
 * Placement follows the convention the user is asking for: the footer of the
 * navigation rail, the last control before the page ends, exactly where the
 * products this app imitates put it. It is out of the content flow on purpose
 * — appearance is a setting, not an action, so it must not compete with the
 * nav items above it for attention.
 *
 * Radio semantics, one name, three options. "System" is a real, labelled
 * choice rather than a hidden default: a control that silently follows the OS
 * teaches the user that the button does not work.
 */

const OPTIONS: ReadonlyArray<{
  value: ThemePreference;
  label: string;
  icon: IconName;
  hint: string;
}> = [
  { value: 'light', label: 'Light', icon: 'sun', hint: 'Always light' },
  { value: 'system', label: 'System', icon: 'monitor', hint: 'Match this device' },
  { value: 'dark', label: 'Dark', icon: 'moon', hint: 'Always dark' },
];

export function ThemeToggle() {
  const { preference, resolved, setPreference } = useTheme();

  return (
    <div className="theme-toggle">
      <p className="theme-toggle__label" id="theme-toggle-label">
        <Icon name={resolved === 'dark' ? 'moon' : 'sun'} size={12} />
        <span>Appearance</span>
      </p>

      <div
        className="theme-toggle__group"
        role="radiogroup"
        aria-labelledby="theme-toggle-label"
      >
        {OPTIONS.map((option) => (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={preference === option.value}
            className="theme-toggle__option"
            // `tabindex` roving: a radiogroup is ONE tab stop, arrows move
            // within it — which is what the ARIA pattern requires and what a
            // keyboard user expects from a segmented control.
            tabIndex={preference === option.value ? 0 : -1}
            title={option.hint}
            onClick={() => setPreference(option.value)}
            onKeyDown={(event) => {
              if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
              event.preventDefault();
              const index = OPTIONS.findIndex((item) => item.value === preference);
              const delta = event.key === 'ArrowRight' ? 1 : -1;
              const next = OPTIONS[(index + delta + OPTIONS.length) % OPTIONS.length];
              setPreference(next.value);
              const group = event.currentTarget.parentElement;
              const buttons = group?.querySelectorAll<HTMLButtonElement>('[role="radio"]');
              buttons?.[(index + delta + OPTIONS.length) % OPTIONS.length]?.focus();
            }}
          >
            <Icon name={option.icon} size={14} />
            <span>{option.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
