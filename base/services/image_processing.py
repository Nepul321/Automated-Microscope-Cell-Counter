from io import BytesIO
from time import perf_counter

import cv2
import numpy as np
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

from .analysis import analyze_image
from base.models import CellImage


def create_png_preview(image_bytes: bytes) -> bytes:
    try:
        with Image.open(BytesIO(image_bytes)) as source:
            source.seek(0)
            preview = ImageOps.exif_transpose(source)

            if preview.mode.startswith("I;16") or preview.mode in ("I", "F"):
                pixels = np.asarray(preview, dtype=np.float32)
                finite_pixels = pixels[np.isfinite(pixels)]
                if finite_pixels.size == 0:
                    raise ValueError("Image contains no finite pixel values.")

                low, high = np.percentile(finite_pixels, (1, 99))
                normalized = np.zeros(pixels.shape, dtype=np.uint8)
                if high > low:
                    clipped = np.clip(pixels, low, high)
                    finite_mask = np.isfinite(clipped)
                    normalized[finite_mask] = (
                        (clipped[finite_mask] - low) * (255 / (high - low))
                    ).astype(np.uint8)
                preview = Image.fromarray(normalized)
            elif preview.mode not in ("1", "L", "RGB", "RGBA"):
                has_alpha = (
                    "A" in preview.getbands()
                    or "transparency" in preview.info
                )
                preview = preview.convert("RGBA" if has_alpha else "RGB")
            elif preview.mode == "1":
                preview = preview.convert("L")

            preview.thumbnail((512, 512), Image.Resampling.LANCZOS)
            output = BytesIO()
            preview.save(output, format="PNG", optimize=True)
            return output.getvalue()
    except (OSError, ValueError) as error:
        raise ValueError("Unable to create a PNG preview for this image.") from error


def process_cell_image(cell_image: CellImage) -> CellImage:

    # 1. Read the uploaded image
    with cell_image.uploaded_image.open("rb") as file:
        image_bytes = file.read()

    image_array = np.frombuffer(
        image_bytes,
        dtype=np.uint8
    )

    image = cv2.imdecode(
        image_array,
        cv2.IMREAD_GRAYSCALE
    )

    if image is None:
        raise ValueError("Unable to decode uploaded image.")

    preview_bytes = create_png_preview(image_bytes)

    # 2. Execute the analysis pipeline
    start = perf_counter()

    results = analyze_image(image)

    elapsed = (perf_counter() - start) * 1000

    # 3. Encode the annotated image
    success, encoded = cv2.imencode(
        ".png",
        results["annotated_image"]
    )

    if not success:
        raise ValueError("Unable to encode processed image.")

    # 4. Save the browser-friendly preview and processed image
    preview_filename = f"cell_image_{cell_image.pk}_preview.png"
    cell_image.preview_image.save(
        preview_filename,
        ContentFile(preview_bytes),
        save=False,
    )

    filename = f"cell_image_{cell_image.pk}_processed.png"

    cell_image.processed_image.save(
        filename,
        ContentFile(encoded.tobytes()),
        save=False
    )

    # 5. Store analysis results
    cell_image.cell_count = results["cell_count"]
    cell_image.average_area_px2 = results["average_area_px2"]
    cell_image.measurements = results["measurements"]
    cell_image.processing_time_ms = round(elapsed, 2)

    # 6. Update the database
    cell_image.save(update_fields=[
        "preview_image",
        "processed_image",
        "cell_count",
        "average_area_px2",
        "measurements",
        "processing_time_ms"
    ])

    return cell_image