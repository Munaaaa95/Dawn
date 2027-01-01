import { useEffect, useRef, useState } from "react";

const SIZE = { width: { ideal: 1920 }, height: { ideal: 1080 } };
const PROBLEMS = {
  NotAllowedError: "Camera access is blocked. Allow it in your browser's site settings, or upload a photo instead.",
  NotFoundError: "No camera was found. You can upload a photo instead.",
  NotReadableError: "The camera is being used by another app. Close that app and try again.",
};
const stop = (stream) => stream?.getTracks().forEach((t) => t.stop());

/** Live camera, front one first. Nothing leaves the browser until the user submits the photo they took. */
export default function Camera({ onPhoto, onClose, mirror = true }) {
  const box = useRef(null);
  const video = useRef(null);
  const [want, setWant] = useState({ facingMode: { ideal: "user" } });
  const [cameras, setCameras] = useState([]);
  const [back, setBack] = useState(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => box.current.focus(), []);
  useEffect(() => {
    let live = true;
    let stream;
    const start = async () => {
      // browsers only offer the camera on https or localhost
      if (!navigator.mediaDevices?.getUserMedia) {
        setError("The camera is not available here. It needs a secure (https) page. You can upload a photo instead.");
        return;
      }
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { ...want, ...SIZE }, audio: false });
        if (!live) return stop(stream);
        const [track] = stream.getVideoTracks();
        track.onended = () => live && setError("The camera stopped. Close it and try again.");
        setBack(track.getSettings().facingMode === "environment");
        video.current.srcObject = stream;
        const all = await navigator.mediaDevices.enumerateDevices();
        if (live) setCameras(all.filter((d) => d.kind === "videoinput"));
      } catch (e) {
        if (live) setError(PROBLEMS[e.name] || "The camera could not be started. You can upload a photo instead.");
      }
    };
    start();
    return () => {
      live = false;
      stop(stream);
    };
  }, [want]);

  const change = () => {
    const { facingMode, deviceId } = video.current.srcObject.getVideoTracks()[0].getSettings();
    setReady(false);
    if (facingMode) return setWant({ facingMode: { ideal: facingMode === "environment" ? "user" : "environment" } });
    const next = (cameras.findIndex((c) => c.deviceId === deviceId) + 1) % cameras.length;
    setWant({ deviceId: { exact: cameras[next].deviceId } });
  };
  const take = () => {
    const v = video.current;
    const canvas = document.createElement("canvas");
    canvas.width = v.videoWidth;
    canvas.height = v.videoHeight;
    canvas.getContext("2d").drawImage(v, 0, 0); // never mirrored, so label text stays readable
    canvas.toBlob(
      (b) => (b ? onPhoto(new File([b], "camera.jpg", { type: "image/jpeg" })) : setError("The photo could not be taken. Please try again.")),
      "image/jpeg",
      0.95,
    );
  };

  return (
    <div className="camera" ref={box} tabIndex={-1} role="group" aria-label="Camera">
      {error ? (
        <p className="problem" role="alert">{error}</p>
      ) : (
        <video ref={video} className={mirror && !back ? "mirror" : ""} autoPlay playsInline muted onPlaying={() => setReady(true)} />
      )}
      <div className="actions">
        {!error && <button type="button" className="pick solid" disabled={!ready} onClick={take}>{ready ? "Take photo" : "Starting camera"}</button>}
        {!error && cameras.length > 1 && <button type="button" className="pick" disabled={!ready} onClick={change}>Switch camera</button>}
        <button type="button" className="pick" onClick={onClose}>Close camera</button>
      </div>
    </div>
  );
}
