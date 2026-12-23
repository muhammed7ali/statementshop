"""
Turn an ordinary studio photo (garment on a plain background) into a transparent,
tightly-cropped "hanging" image for the rail.

* Only the background that is connected to the picture's border is removed, so the
  garment itself (and anything enclosed by it) is never eaten, even for light colours.
* Edges are feathered and colour-decontaminated so there is no white halo on dark backdrops.
* The crop is symmetric around the hanger hook, so the hook is the image's top-centre:
  that is the point that rests on the cable and the pivot the garment swings from.
* If the photo can't be processed safely (busy background, garment the same colour as the
  background, ...) we return None and the original upload is kept untouched.
"""
import io
import logging

import numpy as np
from PIL import Image, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

MAX_WORK_SIDE = 1600      # photos larger than this are scaled down first
OUTPUT_MAX_WIDTH = 900    # width of the finished cut-out
BORDER_UNIFORM = 0.90     # share of border pixels that must look like the background
BG_TOLERANCE = 20         # max per-channel difference still counted as "background"
MIN_FOREGROUND = 0.03     # a garment must cover at least 3% of the picture
MAX_HOLE_SHARE = 0.06     # enclosed background-coloured gaps smaller than this share of the garment are see-through
MAX_HOLES = 12


def _spread(seed, allowed):
    """Grow `seed` along horizontal runs of `allowed`. Vectorised run labelling."""
    prev = np.zeros_like(allowed)
    prev[:, 1:] = allowed[:, :-1]
    starts = allowed & ~prev
    run_id = np.cumsum(starts.ravel()).reshape(allowed.shape) * allowed
    hit = np.zeros(int(run_id.max()) + 1, dtype=bool)
    hit[run_id[seed & allowed]] = True
    hit[0] = False
    return hit[run_id] & allowed


def flood_from_border(candidate):
    """Pixels of `candidate` reachable from the image border through `candidate` pixels."""
    border = np.zeros_like(candidate)
    border[0, :] = border[-1, :] = True
    border[:, 0] = border[:, -1] = True
    bg = candidate & border
    count = -1
    for _ in range(200):  # converges in a handful of passes for real photos
        bg = _spread(bg, candidate)
        bg = _spread(bg.T, candidate.T).T
        now = int(bg.sum())
        if now == count:
            break
        count = now
    return bg


def _grow_component(seed_yx, allowed):
    """The connected component of `allowed` that contains one seed pixel."""
    comp = np.zeros_like(allowed)
    comp[seed_yx] = True
    count = -1
    for _ in range(200):
        comp = _spread(comp, allowed)
        comp = _spread(comp.T, allowed.T).T
        now = int(comp.sum())
        if now == count:
            break
        count = now
    return comp


def see_through_holes(enclosed, garment_area):
    """
    Background-coloured regions fully enclosed by the garment (e.g. the neck opening seen
    past the hanger). Small ones are genuinely see-through; big ones (the body of a white
    tee) are part of the garment and must be kept.
    """
    holes = np.zeros_like(enclosed)
    remaining = enclosed.copy()
    for _ in range(MAX_HOLES):
        found = np.argwhere(remaining)
        if not len(found):
            break
        comp = _grow_component(tuple(found[0]), remaining)
        remaining &= ~comp
        if comp.sum() <= MAX_HOLE_SHARE * garment_area:
            holes |= comp
    return holes


def _band(mask, radius):
    size = radius * 2 + 1
    img = Image.fromarray((mask * 255).astype(np.uint8))
    grown = np.asarray(img.filter(ImageFilter.MaxFilter(size))) > 0
    shrunk = np.asarray(img.filter(ImageFilter.MinFilter(size))) > 0
    return grown & ~shrunk


def has_transparency(img):
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        alpha = np.asarray(img.convert("RGBA"))[:, :, 3]
        edge = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]])
        return bool((edge < 128).mean() > 0.5)
    return False


def cutout(img):
    """Return a tightly cropped RGBA PIL image, or None if it can't be done safely."""
    img = ImageOps.exif_transpose(img)
    if has_transparency(img):
        return None  # already a cut-out: leave it alone
    img = img.convert("RGB")
    if max(img.size) > MAX_WORK_SIDE:
        scale = MAX_WORK_SIDE / max(img.size)
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)

    px = np.asarray(img).astype(np.int16)
    edge = np.concatenate([px[0], px[-1], px[:, 0], px[:, -1]])
    bg_color = np.median(edge, axis=0)
    close = (np.abs(edge - bg_color).max(axis=1) <= BG_TOLERANCE).mean()
    if close < BORDER_UNIFORM:
        logger.info("cutout skipped: background is not uniform (%.0f%%)", close * 100)
        return None

    dist = np.abs(px - bg_color).max(axis=2).astype(np.float32)
    candidate = dist <= BG_TOLERANCE
    background = flood_from_border(candidate)
    foreground = ~background
    if foreground.mean() < MIN_FOREGROUND:
        logger.info("cutout skipped: garment too close to the background colour")
        return None
    holes = see_through_holes(candidate & foreground, int(foreground.sum()))
    foreground &= ~holes

    # Soft alpha only in a thin band around the outline; solid inside, clear outside.
    alpha = foreground.astype(np.float32)
    band = _band(foreground, 2)
    alpha[band] = np.clip((dist[band] - 4) / 40.0, 0, 1)
    alpha[~foreground & ~band] = 0

    # Remove the background colour from semi-transparent edge pixels (no white fringe).
    rgb = px.astype(np.float32)
    soft = (alpha > 0) & (alpha < 1)
    rgb[soft] = np.clip((rgb[soft] - (1 - alpha[soft, None]) * bg_color) / np.maximum(alpha[soft, None], 0.08), 0, 255)

    out = np.dstack([rgb, alpha * 255]).astype(np.uint8)
    solid = alpha > 0.5
    rows, cols = np.where(solid)
    top, bottom, left, right = rows.min(), rows.max(), cols.min(), cols.max()

    # Pivot = where the hook touches the cable = centre of the top few rows of the garment.
    top_cols = np.where(solid[top: top + 8].any(axis=0))[0]
    pivot = int(round(top_cols.mean()))
    half = max(pivot - left, right - pivot) + 8
    pad = 6
    canvas = Image.new("RGBA", (half * 2, bottom - top + 1 + pad * 2), (0, 0, 0, 0))
    canvas.paste(Image.fromarray(out, "RGBA").crop((left, top, right + 1, bottom + 1)),
                 (half - (pivot - left), pad))
    if canvas.width > OUTPUT_MAX_WIDTH:
        scale = OUTPUT_MAX_WIDTH / canvas.width
        canvas = canvas.resize((OUTPUT_MAX_WIDTH, round(canvas.height * scale)), Image.LANCZOS)
    return canvas


def cutout_to_webp(fileobj):
    """File-like in -> webp bytes, or None. Never raises on bad input."""
    try:
        fileobj.seek(0)
        result = cutout(Image.open(fileobj))
        if result is None:
            return None
        buf = io.BytesIO()
        result.save(buf, "WEBP", quality=90, method=4)
        return buf.getvalue()
    except Exception:  # corrupt/unsupported file: keep the original, never block saving
        logger.exception("cutout failed")
        return None
