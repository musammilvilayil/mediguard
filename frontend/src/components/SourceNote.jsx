import { formatDay } from "../utils/text.js";

/** Where a record comes from. It stands below everything that was taken from somewhere. */
export default function SourceNote({ source, url, reference, updated, verified, label = "Source" }) {
  if (!source) return <p className="aside">{label}: not recorded.</p>;
  const link = url ?? source.url;
  return (
    <p className="aside source-note">
      {label}: {source.name}
      {reference && `, ${reference}`}
      {source.licence && (
        <>
          {" ("}
          {source.licence_url ? (
            <a href={source.licence_url} target="_blank" rel="noreferrer">
              {source.licence}
            </a>
          ) : (
            source.licence
          )}
          )
        </>
      )}
      .{updated && ` Dated ${formatDay(updated)}.`}
      {verified && ` Checked on ${formatDay(verified)}.`}
      {link && (
        <>
          {" "}
          <a href={link} target="_blank" rel="noreferrer">
            Open the source
          </a>
        </>
      )}
    </p>
  );
}
