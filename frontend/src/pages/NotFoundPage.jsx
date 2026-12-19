import { Link } from "react-router";

export default function NotFoundPage() {
  return (
    <>
      <h1>Page not found</h1>
      <p>
        The address may be mistyped. <Link to="/">Go to the home page</Link>.
      </p>
    </>
  );
}
