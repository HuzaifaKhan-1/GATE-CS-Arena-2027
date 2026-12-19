export interface ScreenCaptureSession {
  stream: MediaStream;
  videoEl: HTMLVideoElement;
  track: MediaStreamTrack;
  nativeCropped: boolean;
  stop: () => void;
}

export interface CapturedFrame {
  dataUrl: string;
  signature: Uint8Array;
}

interface CropTargetStatic {
  fromElement: (element: Element) => Promise<unknown>;
}

interface CroppableTrack extends MediaStreamTrack {
  cropTo?: (target: unknown) => Promise<void>;
}

let ocrWorkerPromise: Promise<import("tesseract.js").Worker> | null = null;

export function isScreenCaptureSupported(): boolean {
  return (
    typeof navigator !== "undefined" &&
    Boolean(navigator.mediaDevices?.getDisplayMedia)
  );
}

export async function startPlayerScreenCapture(
  playerElement: HTMLElement | null
): Promise<ScreenCaptureSession> {
  const constraints = {
    video: { frameRate: { ideal: 2, max: 5 } },
    audio: false,
    preferCurrentTab: true,
  } as DisplayMediaStreamOptions & { preferCurrentTab?: boolean };

  const stream = await navigator.mediaDevices.getDisplayMedia(constraints);
  const track = stream.getVideoTracks()[0] as CroppableTrack | undefined;
  if (!track) {
    stream.getTracks().forEach((t) => t.stop());
    throw new Error("No video track was shared.");
  }

  let nativeCropped = false;
  const CropTargetCtor = (window as unknown as { CropTarget?: CropTargetStatic }).CropTarget;
  if (CropTargetCtor?.fromElement && typeof track.cropTo === "function" && playerElement) {
    try {
      const target = await CropTargetCtor.fromElement(playerElement);
      await track.cropTo(target);
      nativeCropped = true;
    } catch {
      // User may have selected a separate window/screen; fall back cleanly.
      nativeCropped = false;
    }
  }

  const videoEl = document.createElement("video");
  videoEl.muted = true;
  videoEl.playsInline = true;
  videoEl.srcObject = stream;
  await videoEl.play();

  // Wait briefly for first frame dimensions
  if (videoEl.videoWidth === 0) {
    await new Promise<void>((resolve) => {
      const onLoaded = () => {
        videoEl.removeEventListener("loadedmetadata", onLoaded);
        resolve();
      };
      videoEl.addEventListener("loadedmetadata", onLoaded);
      setTimeout(resolve, 600);
    });
  }

  return {
    stream,
    videoEl,
    track,
    nativeCropped,
    stop: () => {
      stream.getTracks().forEach((t) => t.stop());
      videoEl.srcObject = null;
    },
  };
}

export function grabPlayerFrame(
  session: ScreenCaptureSession,
  playerElement: HTMLElement | null
): CapturedFrame | null {
  const { videoEl, nativeCropped, track } = session;
  const vw = videoEl.videoWidth;
  const vh = videoEl.videoHeight;
  if (!vw || !vh) return null;

  let sx = 0;
  let sy = 0;
  let sw = vw;
  let sh = vh;

  const settings = track.getSettings?.() as MediaTrackSettings & { displaySurface?: string };
  const isBrowserTab = settings?.displaySurface === "browser";

  if (!nativeCropped && isBrowserTab && playerElement && window.innerWidth > 0 && window.innerHeight > 0) {
    const rect = playerElement.getBoundingClientRect();
    if (rect.width > 80 && rect.height > 80) {
      const scaleX = vw / window.innerWidth;
      const scaleY = vh / window.innerHeight;
      const cx = Math.max(0, Math.round(rect.left * scaleX));
      const cy = Math.max(0, Math.round(rect.top * scaleY));
      const cw = Math.min(vw - cx, Math.round(rect.width * scaleX));
      const ch = Math.min(vh - cy, Math.round(rect.height * scaleY));
      if (cw > 80 && ch > 80) {
        sx = cx;
        sy = cy;
        sw = cw;
        sh = ch;
      }
    }
  }

  const targetW = Math.min(960, sw);
  const targetH = Math.max(1, Math.round(sh * (targetW / sw)));

  const canvas = document.createElement("canvas");
  canvas.width = targetW;
  canvas.height = targetH;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;

  ctx.drawImage(videoEl, sx, sy, sw, sh, 0, 0, targetW, targetH);
  const dataUrl = canvas.toDataURL("image/jpeg", 0.82);

  // Build 32x18 grayscale signature for fast scene/slide-change detection
  const sigW = 32;
  const sigH = 18;
  const sigCanvas = document.createElement("canvas");
  sigCanvas.width = sigW;
  sigCanvas.height = sigH;
  const sigCtx = sigCanvas.getContext("2d");
  const signature = new Uint8Array(sigW * sigH);
  if (sigCtx) {
    sigCtx.drawImage(canvas, 0, 0, sigW, sigH);
    const pixels = sigCtx.getImageData(0, 0, sigW, sigH).data;
    for (let i = 0, p = 0; i < signature.length; i++, p += 4) {
      signature[i] = Math.round(0.299 * pixels[p] + 0.587 * pixels[p + 1] + 0.114 * pixels[p + 2]);
    }
  }

  return { dataUrl, signature };
}

export function computeFrameDiff(a: Uint8Array | null, b: Uint8Array): number {
  if (!a || a.length !== b.length || a.length === 0) return 1;
  let total = 0;
  for (let i = 0; i < a.length; i++) {
    total += Math.abs(a[i] - b[i]);
  }
  return total / (a.length * 255);
}

export async function runBrowserOcr(imageDataUrl: string): Promise<string> {
  if (!ocrWorkerPromise) {
    ocrWorkerPromise = import("tesseract.js").then(({ createWorker }) => createWorker("eng"));
  }
  try {
    const worker = await ocrWorkerPromise;
    const {
      data: { text },
    } = await worker.recognize(imageDataUrl);
    return text || "";
  } catch {
    ocrWorkerPromise = null;
    return "";
  }
}
