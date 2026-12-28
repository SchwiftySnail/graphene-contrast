from PIL import Image
import json
from pathlib import Path

p = Path("docs/assets")
size = Image.open(
    p / (json.loads((p / "cases.json").read_text())[0]["stem"] + ".png")
).size
Path("tmp").mkdir(exist_ok=True)
for key, dims, value in [
    ("empty", size, 0),
    ("short", (100, 100), 255),
    ("full", size, 255),
]:
    Image.new("L", dims, value).save("tmp/" + key + ".png")
