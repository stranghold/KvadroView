from pathlib import Path

from PIL import Image, ImageDraw


def build_icon(output: Path, size: int = 256) -> None:
    img = Image.new("RGBA", (size, size), (25, 30, 45, 255))
    draw = ImageDraw.Draw(img)

    # Gradient backdrop
    for y in range(size):
        shade = int(50 + (y / size) * 40)
        draw.line((0, y, size, y), fill=(shade, shade + 5, shade + 15, 255))

    # Drone arms
    arm_color = (0, 180, 200, 255)
    arm_width = int(size * 0.08)
    draw.line((size * 0.2, size * 0.2, size * 0.45, size * 0.45), fill=arm_color, width=arm_width)
    draw.line((size * 0.8, size * 0.2, size * 0.55, size * 0.45), fill=arm_color, width=arm_width)
    draw.line((size * 0.2, size * 0.8, size * 0.45, size * 0.55), fill=arm_color, width=arm_width)
    draw.line((size * 0.8, size * 0.8, size * 0.55, size * 0.55), fill=arm_color, width=arm_width)

    # Rotors
    rotor_outer = int(size * 0.22)
    rotor_inner = int(size * 0.15)
    rotor_centers = [
        (size * 0.18, size * 0.18),
        (size * 0.82, size * 0.18),
        (size * 0.18, size * 0.82),
        (size * 0.82, size * 0.82),
    ]
    for cx, cy in rotor_centers:
        draw.ellipse((cx - rotor_outer, cy - rotor_outer, cx + rotor_outer, cy + rotor_outer), fill=(10, 120, 140, 140))
        draw.ellipse((cx - rotor_inner, cy - rotor_inner, cx + rotor_inner, cy + rotor_inner), fill=(230, 250, 255, 255))

    # Drone body
    body_radius = int(size * 0.16)
    draw.ellipse(
        (
            size / 2 - body_radius,
            size / 2 - body_radius,
            size / 2 + body_radius,
            size / 2 + body_radius,
        ),
        fill=(255, 255, 255, 255),
    )

    # Camera lens
    lens_radius = int(size * 0.07)
    draw.ellipse(
        (
            size / 2 - lens_radius,
            size / 2 - lens_radius,
            size / 2 + lens_radius,
            size / 2 + lens_radius,
        ),
        fill=(20, 60, 120, 255),
    )

    # Highlight
    highlight_radius = int(size * 0.03)
    draw.ellipse(
        (
            size / 2 - highlight_radius,
            size / 2 - highlight_radius - lens_radius * 0.4,
            size / 2 - highlight_radius + highlight_radius,
            size / 2 - highlight_radius + highlight_radius,
        ),
        fill=(180, 230, 255, 180),
    )

    # Branding bar
    bar_height = int(size * 0.07)
    draw.rectangle((size * 0.2, size * 0.78, size * 0.8, size * 0.78 + bar_height), fill=(0, 150, 170, 255))
    draw.text((size * 0.32, size * 0.79), "VGK", fill=(255, 255, 255, 255))

    sizes = [256, 128, 64, 32, 16]
    img.save(output, format="ICO", sizes=[(s, s) for s in sizes])


if __name__ == "__main__":
    target = Path(__file__).with_name("yavgk_icon.ico")
    build_icon(target)

