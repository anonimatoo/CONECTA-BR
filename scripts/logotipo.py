"""Importa a imagem oficial e gera as variantes usadas na interface e na PWA."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile

from PIL import Image, ImageOps

parser = ArgumentParser()
parser.add_argument("imagem", type=Path)
original = parser.parse_args().imagem.resolve(strict=True)
root = Path(__file__).resolve().parent.parent
public = root / "frontend" / "public"
assets = root / "assets"
with Image.open(original) as source:
    if source.format not in {"PNG", "JPEG", "WEBP"}:
        raise SystemExit("Use um arquivo PNG, JPG ou WebP.")
    extension = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[source.format]
    image = ImageOps.exif_transpose(source).convert("RGBA")
    image.thumbnail((1254, 1254), Image.Resampling.LANCZOS)
    image.save(public / "logo.webp", "WEBP", quality=88, method=6)
    for size in (192, 512):
        cover = ImageOps.contain(image, (size, size), method=Image.Resampling.LANCZOS)
        icon = Image.new("RGBA", (size, size), "#050505")
        icon.alpha_composite(cover, ((size - cover.width) // 2, (size - cover.height) // 2))
        icon.save(public / f"icon-{size}.png", optimize=True)
    assets.mkdir(exist_ok=True)
    copyfile(original, assets / f"logotipo-original.{extension}")
print("Logotipo importado. Recompile o frontend para exibir a arte.")
