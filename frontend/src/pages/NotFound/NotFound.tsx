import { ButtonLink } from '../../components/common/Button/Button';
import { NotFoundState } from '../../components/common/NotFoundState/NotFoundState';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './NotFound.scss';

/** Catch-all route. */
export function NotFound() {
  useDocumentTitle('Page Not Found');
  return (
    <div className="page not-found">
      <NotFoundState
        heading="h1"
        title="Page not found"
        description="The page you are looking for does not exist or may have been moved."
        action={
          <ButtonLink to="/" variant="primary" icon="arrow-left">
            Back to dashboard
          </ButtonLink>
        }
      />
    </div>
  );
}
