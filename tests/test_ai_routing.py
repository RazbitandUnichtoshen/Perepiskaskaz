import sys
from pathlib import Path
import base64

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot import build_openrouter_content


def test_openrouter_content_stays_text_only_without_images():
    assert build_openrouter_content("hello") == "hello"


def test_openrouter_content_encodes_images_as_data_urls():
    payload = build_openrouter_content("describe this", [b"fake-jpeg"])
    assert payload[0] == {"type": "text", "text": "describe this"}
    assert payload[1]["type"] == "image_url"
    assert payload[1]["image_url"]["url"] == (
        "data:image/jpeg;base64," + base64.b64encode(b"fake-jpeg").decode("ascii")
    )


def test_openrouter_content_supports_multiple_images():
    payload = build_openrouter_content("compare", [b"one", b"two"])
    assert len(payload) == 3
    assert payload[1]["image_url"]["url"].endswith(base64.b64encode(b"one").decode("ascii"))
    assert payload[2]["image_url"]["url"].endswith(base64.b64encode(b"two").decode("ascii"))
