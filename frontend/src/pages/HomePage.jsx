import SystemStatus from "../components/SystemStatus.jsx";

export default function HomePage() {
  return (
    <>
      <h1>Screen a medicine package from a photo</h1>
      <p className="lead">
        MediGuard compares the name, batch number and dates printed on a package with reference records,
        and tells you what matched, what conflicted and what it could not read.
      </p>
      <SystemStatus />
      <p>
        Sign-in and photo upload work through the API today. Their screens are the next part of the build.
      </p>
    </>
  );
}
