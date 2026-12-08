from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "android-manager" / "app" / "src" / "main" / "res" / "drawable-nodpi" / "skaz_app_icon.png"
TARGET = Path(__file__).resolve().parent / "skaz.ico"

def main():
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Android launcher icon not found: {SOURCE}")
    image = Image.open(SOURCE).convert("RGBA")
    if image.width != image.height:
        side = min(image.size)
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        image = image.crop((left, top, left + side, top + side))
    image.save(TARGET, format="ICO", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    print(f"Created {TARGET} from {SOURCE}")

if __name__ == "__main__":
    main()
