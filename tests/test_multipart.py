import asyncio
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("SESSDATA", "test_sessdata")

if "mcp.server.fastmcp" not in sys.modules:
    try:
        import mcp.server.fastmcp  # noqa: F401
    except ImportError:
        mcp_mod = types.ModuleType("mcp")
        mcp_server = types.ModuleType("mcp.server")
        mcp_fastmcp = types.ModuleType("mcp.server.fastmcp")

        class _DummyFastMCP:
            def __init__(self, *args, **kwargs):
                pass

            def tool(self, *args, **kwargs):
                def decorator(fn):
                    return fn
                return decorator

            def run(self, *args, **kwargs):
                pass

        mcp_fastmcp.FastMCP = _DummyFastMCP
        sys.modules["mcp"] = mcp_mod
        sys.modules["mcp.server"] = mcp_server
        sys.modules["mcp.server.fastmcp"] = mcp_fastmcp

from bilibili_video_info_mcp import bilibili_api, server  # noqa: E402


class TestMultiPartVideo(unittest.TestCase):
    def test_extract_video_ref_parses_page_query(self):
        url = (
            "https://www.bilibili.com/video/BV1Zm42137GG/"
            "?buvid=XU9695&p=3&plat_id=116"
        )
        bvid, page = bilibili_api.extract_video_ref(url)
        self.assertEqual(bvid, "BV1Zm42137GG")
        self.assertEqual(page, 3)

    def test_extract_video_ref_resolves_short_url_with_page(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.url = "https://www.bilibili.com/video/BV1Zm42137GG/?p=3"
        with patch.object(bilibili_api.requests, "head", return_value=mock_resp):
            bvid, page = bilibili_api.extract_video_ref("https://b23.tv/abcdef")
        self.assertEqual(bvid, "BV1Zm42137GG")
        self.assertEqual(page, 3)

    def test_get_video_basic_info_selects_page_cid(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "code": 0,
            "data": {
                "aid": 123456,
                "cid": 11111,
                "pages": [
                    {"cid": 11111, "page": 1, "part": "P1"},
                    {"cid": 22222, "page": 2, "part": "P2"},
                    {"cid": 33333, "page": 3, "part": "P3 江南"},
                ],
            },
        }
        with patch.object(bilibili_api.requests, "get", return_value=mock_resp):
            aid, cid, err = bilibili_api.get_video_basic_info("BV1Zm42137GG", page=3)
        self.assertIsNone(err)
        self.assertEqual(aid, 123456)
        self.assertEqual(cid, 33333)

    def test_get_video_basic_info_default_page_p1(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "code": 0,
            "data": {
                "aid": 123456,
                "cid": 11111,
                "pages": [
                    {"cid": 11111, "page": 1, "part": "P1"},
                    {"cid": 22222, "page": 2, "part": "P2"},
                ],
            },
        }
        with patch.object(bilibili_api.requests, "get", return_value=mock_resp):
            aid, cid, err = bilibili_api.get_video_basic_info("BV1Zm42137GG")
        self.assertIsNone(err)
        self.assertEqual(aid, 123456)
        self.assertEqual(cid, 11111)

    def test_get_video_basic_info_out_of_range_page(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "code": 0,
            "data": {
                "aid": 123456,
                "cid": 11111,
                "pages": [
                    {"cid": 11111, "page": 1, "part": "P1"},
                ],
            },
        }
        with patch.object(bilibili_api.requests, "get", return_value=mock_resp):
            aid, cid, err = bilibili_api.get_video_basic_info("BV1Zm42137GG", page=5)
        self.assertIsNone(aid)
        self.assertIsNone(cid)
        self.assertIsNotNone(err)

    def test_server_get_subtitles_uses_page_cid(self):
        url = "https://www.bilibili.com/video/BV1Zm42137GG/?p=3"
        view_resp = MagicMock()
        view_resp.raise_for_status.return_value = None
        view_resp.json.return_value = {
            "code": 0,
            "data": {
                "aid": 123456,
                "cid": 11111,
                "pages": [
                    {"cid": 11111, "page": 1, "part": "P1"},
                    {"cid": 33333, "page": 3, "part": "P3 江南"},
                ],
            },
        }
        captured = {}

        def fake_get_subtitles(aid, cid):
            captured["aid"] = aid
            captured["cid"] = cid
            return [{"lan": "zh-CN", "content": ["江南"]}], None

        with (
            patch.object(bilibili_api.requests, "get", return_value=view_resp),
            patch.object(bilibili_api, "get_subtitles", side_effect=fake_get_subtitles),
        ):
            res = asyncio.run(server.get_subtitles(url))

        self.assertEqual(captured, {"aid": 123456, "cid": 33333})
        self.assertEqual(res, [{"lan": "zh-CN", "content": ["江南"]}])


if __name__ == "__main__":
    unittest.main()
