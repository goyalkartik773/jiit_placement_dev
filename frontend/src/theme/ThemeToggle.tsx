import { Icon } from '../components/common/Icon/Icon';
import { useTheme } from './ThemeProvider';
import './ThemeToggle.scss';

/**
 * Lightweight, 1-click appearance toggle pill matching the user's reference design.
 * Displays a soft pill with icon + "Light theme" / "Dark theme".
 */
export function ThemeToggle() {
  const { resolved, toggle } = useTheme();

  const isDark = resolved === 'dark';

  return (
    <div className="theme-toggle">
      <button
        type="button"
        className="theme-toggle__pill"
        onClick={toggle}
        title={`Click to switch to ${isDark ? 'light' : 'dark'} theme`}
        aria-label={`Current theme: ${isDark ? 'Dark theme' : 'Light theme'}. Click to toggle.`}
      >
        <span className="theme-toggle__icon" aria-hidden="true">
          <Icon name={isDark ? 'moon' : 'sun'} size={15} />
        </span>
        <span className="theme-toggle__text">
          {isDark ? 'Dark theme' : 'Light theme'}
        </span>
      </button>
    </div>
  );
}

