"""Films: filmed from a page, sent as video to Telegram and LinkedIn; a refused upload never costs the post.
Run: python -m unittest discover tests"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests

from agent import bespoke, linkedin, telegram
from tests.test_premium import has_chrome

PAGE = ("<style>@keyframes r{from{transform:none}to{transform:translateX(900px)}}</style><div data-film='9'><div class='a' style='width:100px;height:100px;"
        "background:#f00;animation:r 4s linear;--d:2s'></div><img src='{{headshot}}' style='width:100px'>Sagar Kerhalkar</div>")


def reply(js=None, status=200, headers=None):
    r = requests.Response()
    r.status_code, r._content = status, __import__("json").dumps(js or {}).encode()
    r.headers.update(headers or {})
    return r


class Film(unittest.TestCase):
    @unittest.skipUnless(has_chrome(), "needs Chrome")
    def test_a_page_is_filmed_at_exact_moments(self):
        a, b, c = [list(bespoke.film.pictures(*bespoke.pages_of(PAGE)[0], bespoke.pages_of(PAGE)[1], [t]))[0] for t in (0, 4, 8)]
        self.assertEqual([im.getpixel((x, 50))[:3] for im, x in ((a, 50), (b, 500), (c, 950))], [(255, 0, 0)] * 3)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(bespoke.film, "FPS", 1), mock.patch.object(bespoke.film.video, "__defaults__", (0, 1, (), 9)):
            out = bespoke.render(Path(t) / "x.jpg", {"html": PAGE}, "Sagar Kerhalkar")
            self.assertEqual((out.suffix, out.exists(), out.with_suffix(".jpg").exists()), (".mp4", True, True))

    def test_finished_film_is_copied_with_its_still(self):
        with tempfile.TemporaryDirectory() as t:
            out = bespoke.render(Path(t) / "x.jpg", {"film": "assets/films/day-06.mp4"}, "Sagar Kerhalkar")
            self.assertGreater(out.stat().st_size, 10 ** 6)
            self.assertTrue(out.with_suffix(".jpg").exists())

    def test_video_goes_up_in_parts_and_a_refusal_posts_the_still(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(linkedin, "_headers", lambda **k: {}), mock.patch.object(linkedin, "person_urn", lambda: "p"), \
                mock.patch.object(linkedin.time, "sleep"):
            f = Path(t) / "x.mp4"
            f.write_bytes(b"0123456789")
            f.with_suffix(".jpg").write_bytes(b"j")
            up = {"value": {"video": "urn:li:video:1", "uploadToken": "", "uploadInstructions": [
                {"firstByte": 0, "lastByte": 5, "uploadUrl": "https://a"}, {"firstByte": 6, "lastByte": 9, "uploadUrl": "https://b"}]}}
            with mock.patch.object(linkedin.requests, "post", side_effect=[reply(up), reply(), reply({}, 201, {"x-restli-id": "u"})]) as post, \
                    mock.patch.object(linkedin.requests, "put", side_effect=[reply(headers={"etag": '"1"'}), reply(headers={"etag": "2"})]) as put, \
                    mock.patch.object(linkedin.requests, "get", side_effect=[reply({"status": "PROCESSING"}), reply({"status": "AVAILABLE"})]):
                self.assertEqual(linkedin.create_post("t", f, "alt", doc_title="T"), "u")
            self.assertEqual([c[1]["data"] for c in put.call_args_list], [b"012345", b"6789"])
            self.assertEqual(post.call_args_list[1][1]["json"]["finalizeUploadRequest"]["uploadedPartIds"], ["1", "2"])
            self.assertEqual(post.call_args_list[2][1]["json"]["content"], {"media": {"title": "T", "id": "urn:li:video:1"}})
            with mock.patch.object(linkedin.requests, "post", side_effect=[reply({}, 403), reply({}, 201, {"x-restli-id": "u"})]) as post, \
                    mock.patch.object(linkedin, "upload_image", return_value="img") as image:
                linkedin.create_post("t", f, "alt")
            self.assertEqual(image.call_args[0][1], f.with_suffix(".jpg"))
            self.assertEqual(post.call_args[1]["json"]["content"]["media"]["id"], "img")

    def test_telegram_gets_a_video(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(telegram, "_request", return_value=reply({"result": {"message_id": 5}})) as r, \
                mock.patch.object(telegram, "_url", lambda m: m), mock.patch.object(telegram, "chat_id", lambda: "1"), mock.patch.object(telegram, "log"):
            f = Path(t) / "x.mp4"
            f.write_bytes(b"0")
            self.assertEqual(telegram.send_file(f, "c"), 5)
        self.assertEqual((r.call_args[0][1], list(r.call_args[1]["files"])), ("sendVideo", ["video"]))


if __name__ == "__main__":
    unittest.main()
