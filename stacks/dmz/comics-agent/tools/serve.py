"""Starts comics-tools: the comics' verbs (comics_tools.py) and the books' (books.py), one server for both."""
import http.server
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # which `python3 -I` leaves out
import books  # noqa: E402
import comics_tools  # noqa: E402

if __name__ == "__main__":
    for part in (comics_tools, books):
        part.remember()
        threading.Thread(target=part.work, daemon=True).start()
    http.server.ThreadingHTTPServer(("0.0.0.0", 8080), comics_tools.Handler).serve_forever()
