import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="panel">
      <div className="empty">
        <div className="title">Page not found</div>
        <div>
          The route does not exist. <Link to="/overview">Return to Overview</Link>
        </div>
      </div>
    </div>
  );
}
