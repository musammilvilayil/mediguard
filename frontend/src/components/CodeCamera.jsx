import { useEffect, useRef, useState } from "react";

const LOOK_EVERY = 120;
const LONGEST = 960; // enough for small codes, and quick on a phone

const PROBLEMS = {
  NotAllowedError: "The camera is not allowed. Allow it in your browser, or use a photo of the code.",
  NotFoundError: "No camera was found on this device. Use a photo of the code.",
  NotReadableError: "Another program is using the camera. Close it, or use a photo of the code.",
};

/** Looks for a code in the picture of the camera. Nothing leaves the device until one is found. */
export default function CodeCamera({ onFound, onProblem, onStop }) {
  const video = useRef(null);
  const [ready, setReady] = useState(false);
  const calls = useRef({});
  calls.current = { onFound, onProblem };

  useEffect(() => {
    let stream = null;
    let timer = null;
    let stopped = false;
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d", { willReadFrequently: true });

    async function start() {
      if (!navigator.mediaDevices?.getUserMedia) {
        // Browsers only open the camera on https and on localhost.
        throw new Error("The camera needs a secure address (https). Use a photo of the code instead.");
      }
      const [{ readCode }, opened] = await Promise.all([
        import("../services/codeReader.js"),
        navigator.mediaDevices.getUserMedia({
          audio: false,
          video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } },
        }),
      ]);
      stream = opened;
      if (stopped) return stream.getTracks().forEach((track) => track.stop());
      video.current.srcObject = stream;
      await video.current.play();
      setReady(true);
      return look(readCode);
    }

    async function look(readCode) {
      if (stopped) return;
      const { videoWidth: width, videoHeight: height } = video.current;
      if (width) {
        const scale = Math.min(1, LONGEST / Math.max(width, height));
        canvas.width = Math.round(width * scale);
        canvas.height = Math.round(height * scale);
        context.drawImage(video.current, 0, 0, canvas.width, canvas.height);
        const text = await readCode(context.getImageData(0, 0, canvas.width, canvas.height));
        if (stopped) return;
        if (text) {
          navigator.vibrate?.(60);
          calls.current.onFound(text);
          return;
        }
      }
      timer = setTimeout(() => look(readCode).catch(fail), LOOK_EVERY);
    }

    function fail(error) {
      if (stopped || error.name === "AbortError") return;
      calls.current.onProblem(PROBLEMS[error.name] ?? error.message ?? "The camera did not start.");
    }

    start().catch(fail);
    return () => {
      stopped = true;
      clearTimeout(timer);
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  return (
    <div className="viewfinder code-camera">
      <video ref={video} muted playsInline aria-label="Picture of the camera" />
      <div>
        <p role="status">{ready ? "Hold the code inside the corners" : "Starting the camera…"}</p>
        <button type="button" className="quiet" onClick={onStop}>
          Stop the camera
        </button>
      </div>
    </div>
  );
}
