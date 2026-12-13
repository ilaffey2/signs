import "./style.css";
import { placeSigns, prettyType, type Placed } from "./layout";
import type { SignsPayload, ViewMode } from "./types";

const DATA_URL = "/data/detroit-pilot/signs.json";

async function boot() {
  const root = document.querySelector<HTMLDivElement>("#app");
  if (!root) return;

  root.innerHTML = `
    <p class="city-whisper" id="city-name">Detroit</p>
    <div class="stage" id="stage" tabindex="0" aria-label="Detroit, seen through its signs">
      <div class="field" id="field"></div>
    </div>
    <div class="credit" id="credit" aria-live="polite">
      <a href="https://www.mapillary.com/" target="_blank" rel="noopener noreferrer">Mapillary · CC BY-SA</a>
      <span class="focus-line" id="focus-line"></span>
    </div>
  `;

  let payload: SignsPayload;
  try {
    const res = await fetch(DATA_URL);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    payload = await res.json();
  } catch (err) {
    root.querySelector("#focus-line")!.textContent = `Could not load signs.`;
    root.querySelector("#credit")!.classList.add("is-visible");
    console.error(err);
    return;
  }

  const stage = root.querySelector<HTMLDivElement>("#stage")!;
  const field = root.querySelector<HTMLDivElement>("#field")!;
  const cityName = root.querySelector<HTMLParagraphElement>("#city-name")!;
  const credit = root.querySelector<HTMLDivElement>("#credit")!;
  const focusLine = root.querySelector<HTMLSpanElement>("#focus-line")!;

  let mode: ViewMode = "geo";
  let placed: Placed[] = [];
  let focusedId: string | null = null;
  let scale = 1;
  let tx = 0;
  let ty = 0;
  let dragging = false;
  let moved = false;
  let lastX = 0;
  let lastY = 0;
  let pointerId: number | null = null;
  let ignoreClickUntil = 0;

  let driftT = 0;
  let driftX = 0;
  let driftY = 0;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let autoZoom = !reduceMotion;
  let autoZoomT = 0;
  const autoZoomDuration = 36;

  function applyTransform() {
    field.style.transform = `translate(${tx + driftX}px, ${ty + driftY}px) scale(${scale})`;
  }

  function renderField(animate = true) {
    const rect = stage.getBoundingClientRect();
    placed = placeSigns(payload, mode, rect.width, rect.height);
    const existing = new Map(
      [...field.querySelectorAll<HTMLButtonElement>(".sign")].map((el) => [
        el.dataset.id!,
        el,
      ]),
    );

    const keep = new Set(placed.map((s) => s.id));
    existing.forEach((el, id) => {
      if (!keep.has(id)) el.remove();
    });

    placed.forEach((s, i) => {
      let btn = existing.get(s.id);
      if (!btn) {
        btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sign";
        btn.dataset.id = s.id;
        btn.setAttribute("aria-label", prettyType(s));
        const img = document.createElement("img");
        img.src = `/data/detroit-pilot/${s.crop}`;
        img.alt = "";
        img.loading = "lazy";
        img.draggable = false;
        btn.appendChild(img);
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          if (moved || performance.now() < ignoreClickUntil) return;
          setFocus(focusedId === s.id ? null : s.id);
        });
        if (animate) {
          btn.style.animationDelay = `${Math.min(i * 14, 700)}ms`;
          window.setTimeout(
            () => btn!.classList.add("is-ready"),
            Math.min(i * 14, 700) + 1450,
          );
        } else {
          btn.classList.add("is-ready");
        }
        field.appendChild(btn);
      }
      btn.style.left = `${s.x - rect.width / 2}px`;
      btn.style.top = `${s.y - rect.height / 2}px`;
      btn.style.setProperty("--s", `${s.size}px`);
    });
    syncFocusClasses();
  }

  function setFocus(id: string | null) {
    focusedId = id;
    syncFocusClasses();
    cityName.classList.toggle("is-dim", Boolean(id));
    const s = placed.find((p) => p.id === id);
    if (!s) {
      focusLine.textContent = "";
      credit.classList.remove("is-visible");
      return;
    }
    if (s.source_url) {
      focusLine.innerHTML = `<a href="${escapeAttr(s.source_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(s.attribution)}</a>`;
    } else {
      focusLine.textContent = s.attribution;
    }
    credit.classList.add("is-visible");
  }

  function syncFocusClasses() {
    field.querySelectorAll<HTMLButtonElement>(".sign").forEach((el) => {
      const id = el.dataset.id!;
      el.classList.toggle("is-focus", focusedId === id);
      el.classList.toggle("is-dim", Boolean(focusedId) && focusedId !== id);
    });
  }

  function setMode(next: ViewMode) {
    if (next === mode) return;
    mode = next;
    setFocus(null);
    // Reset camera so the new arrangement fills the frame
    scale = 1;
    tx = 0;
    ty = 0;
    autoZoom = false;
    field.style.transition = "opacity 0.55s var(--ease)";
    field.style.opacity = "0";
    window.setTimeout(() => {
      renderField(false);
      field.style.opacity = "1";
      applyTransform();
      window.setTimeout(() => {
        field.style.transition = "";
      }, 560);
    }, 280);
  }

  function toggleMode() {
    setMode(mode === "geo" ? "spectrum" : "geo");
  }

  stage.addEventListener("pointerdown", (e) => {
    dragging = true;
    moved = false;
    lastX = e.clientX;
    lastY = e.clientY;
    pointerId = e.pointerId;
    autoZoom = false;
    // Do NOT capture yet — capturing immediately steals clicks from signs.
  });

  stage.addEventListener("pointermove", (e) => {
    if (!dragging || pointerId !== e.pointerId) return;
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    if (!moved && Math.abs(dx) + Math.abs(dy) > 3) {
      moved = true;
      stage.setPointerCapture(e.pointerId);
      stage.classList.add("is-dragging");
    }
    if (!moved) return;
    tx += dx;
    ty += dy;
    lastX = e.clientX;
    lastY = e.clientY;
    applyTransform();
  });

  const endDrag = (e: PointerEvent) => {
    if (pointerId !== null && pointerId !== e.pointerId) return;
    const wasMoved = moved;
    const onSign = Boolean((e.target as HTMLElement).closest(".sign"));
    dragging = false;
    moved = false;
    pointerId = null;
    stage.classList.remove("is-dragging");
    if (wasMoved) {
      setFocus(null);
      ignoreClickUntil = performance.now() + 250;
    } else if (!onSign) {
      setFocus(null);
      credit.classList.add("is-visible");
      focusLine.textContent =
        payload.meta.attribution_note ||
        "Images © contributors / Mapillary, CC BY-SA";
      window.setTimeout(() => {
        if (!focusedId) credit.classList.remove("is-visible");
      }, 2800);
    }
  };
  stage.addEventListener("pointerup", endDrag);
  stage.addEventListener("pointercancel", endDrag);

  stage.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      autoZoom = false;
      const delta = -e.deltaY * 0.0009;
      const next = clamp(0.55, 2.6, scale * (1 + delta));
      const rect = stage.getBoundingClientRect();
      const cx = e.clientX - rect.left - rect.width / 2;
      const cy = e.clientY - rect.top - rect.height / 2;
      const k = next / scale;
      tx = cx - (cx - tx) * k;
      ty = cy - (cy - ty) * k;
      scale = next;
      applyTransform();
    },
    { passive: false },
  );

  // Single rearrange gesture — Space or double-click (not both firing)
  stage.addEventListener("dblclick", (e) => {
    e.preventDefault();
    e.stopPropagation();
    ignoreClickUntil = performance.now() + 400;
    toggleMode();
  });

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") setFocus(null);
    if (e.key === " " || e.key === "c") {
      e.preventDefault();
      toggleMode();
    }
  });

  const ro = new ResizeObserver(() => renderField(false));
  ro.observe(stage);

  scale = 1;
  applyTransform();
  renderField(true);

  let lastFrame = performance.now();
  function frame(now: number) {
    const dt = Math.min(0.05, (now - lastFrame) / 1000);
    lastFrame = now;

    if (!reduceMotion) {
      driftT += dt;
      // Tiny breath — stay well within the frame
      driftX = Math.sin(driftT * 0.055) * 5 + Math.sin(driftT * 0.023) * 3;
      driftY = Math.cos(driftT * 0.045) * 4 + Math.sin(driftT * 0.019) * 2.5;

      if (autoZoom && mode === "geo") {
        autoZoomT += dt;
        const u = (autoZoomT % autoZoomDuration) / autoZoomDuration;
        const wave = 0.5 - 0.5 * Math.cos(u * Math.PI * 2);
        scale = 0.96 + wave * 0.14;
      }
      applyTransform();
    }

    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}

function clamp(min: number, max: number, n: number) {
  return Math.max(min, Math.min(max, n));
}

function escapeHtml(s: string) {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function escapeAttr(s: string) {
  return escapeHtml(s).replaceAll("'", "&#39;");
}

boot();
