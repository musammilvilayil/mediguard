export default function PhotoTips({ heading = "For a photo that can be read" }) {
  return (
    <section>
      <h2>{heading}</h2>
      <ul className="tips">
        <li>Show the name, the batch number and the expiry date in one photo.</li>
        <li>Use daylight or a bright room, without the flash.</li>
        <li>Tilt shiny strips until the reflection moves off the print.</li>
        <li>Tap the print on your screen to focus, and hold still.</li>
      </ul>
    </section>
  );
}
