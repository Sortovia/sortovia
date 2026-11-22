"""Torrent clients: BiglyBT (Transmission-style remote) answers Test, its torrents are listed like the phone's,
and pause/carry on/remove reach it. The client is a small fake server."""
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import dlqueue  # noqa: E402
import torclients as tc  # noqa: E402

CALLS = []
TORRENTS = [
    {"id": 1, "name": "Done", "status": 6, "percentDone": 1.0, "sizeWhenDone": 100, "downloadDir": "/x/Download/BiglyBT"},
    {"id": 2, "name": "Going", "status": 4, "percentDone": 0.5, "sizeWhenDone": 100, "rateDownload": 2000000,
     "peersConnected": 5, "peersSendingToUs": 3, "eta": 120, "magnetLink": "magnet:?xt=urn:btih:2"},
    {"id": 3, "name": "Queued", "status": 3, "percentDone": 0, "sizeWhenDone": 100},
    {"id": 4, "name": "Broke", "status": 0, "percentDone": 0.1, "sizeWhenDone": 100, "error": 3, "errorString": "no space"},
]


class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.headers.get("X-Transmission-Session-Id") != "abc":
            self.send_response(409)
            self.send_header("X-Transmission-Session-Id", "abc")
            self.end_headers()
            return
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        CALLS.append(req)
        args = {"version": "Source", "az-version": "3"} if req["method"] == "session-get" else \
            {"torrents": TORRENTS} if req["method"] == "torrent-get" else {}
        body = json.dumps({"result": "success", "arguments": args}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class BiglyBT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.c = {"id": "t1", "name": "BiglyBT", "kind": "transmission",
                 "url": "http://127.0.0.1:%d/transmission/rpc" % cls.srv.server_port}

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_test_says_what_it_is(self):
        self.assertIn("BiglyBT", tc.test(self.c))

    def test_jobs_are_grouped_like_the_phone(self):
        jobs = {j["name"]: j for j in tc.tr_jobs(self.c)}
        self.assertEqual(jobs["Done"]["state"], "complete")
        self.assertEqual(dlqueue.tor_group(jobs["Going"]), dlqueue.ACTIVE)
        self.assertEqual(jobs["Going"]["uri"], "magnet:?xt=urn:btih:2")
        self.assertEqual(dlqueue.tor_group(jobs["Queued"]), dlqueue.QUEUED)
        self.assertEqual(jobs["Broke"]["state"], "error")
        self.assertEqual(jobs["Done"]["id"], "t1:1")

    def test_remove_keeps_the_files(self):
        tc.tr_act(self.c, [2], "remove")
        self.assertEqual(CALLS[-1], {"method": "torrent-remove", "arguments": {"ids": [2], "delete-local-data": False}})
        tc.tr_act(self.c, [3], "pause")
        self.assertEqual(CALLS[-1]["method"], "torrent-stop")

    def test_refused_gets_advice(self):
        try:
            tc.test({"kind": "transmission", "url": "http://127.0.0.1:9/transmission/rpc"})
        except tc.ClientError as e:
            self.assertIn("BiglyBT", tc.advice({"kind": "transmission"}, e))
        else:
            self.fail("nothing should answer on port 9")

    def test_phone_address(self):
        self.assertTrue(tc.on_phone({"url": "http://phone:9093/transmission/rpc"}))
        self.assertFalse(tc.on_phone({"url": "http://192.168.1.5:9091/transmission/rpc"}))


if __name__ == "__main__":
    unittest.main()


class NotAWebRemote(unittest.TestCase):
    def test_binary_answer_is_explained(self):
        import socket
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)

        def answer():
            conn, _ = srv.accept()
            conn.recv(1000)
            conn.sendall(b"\x13BitTorrent protocol\x00\x00\xd6\xa1V\xaedSh\r\n\r\n")
            conn.close()
        threading.Thread(target=answer, daemon=True).start()
        c = {"kind": "transmission", "url": "http://127.0.0.1:%d/transmission/rpc" % srv.getsockname()[1]}
        with self.assertRaises(tc.ClientError) as e:
            tc.test(c)
        self.assertIn("port", str(e.exception))
        self.assertNotIn("\x00", str(e.exception))
        srv.close()
