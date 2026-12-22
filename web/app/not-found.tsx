import Link from "next/link";

export default function NotFound() {
  return (
    <div className="page">
      <div className="page-head">
        <h1>Page not found</h1>
        <p>
          There is no page here. Meetings appear once the collection job has captured them. <Link href="/">Home</Link>
        </p>
      </div>
    </div>
  );
}
