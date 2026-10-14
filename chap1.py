"""
This file compiles the code in Web Browser Engineering,
up to and including Chapter 1 (Downloading Web Pages),
without exercises.
"""
NO_OF_ALLOWED_REDIRECTS = 4

import re
import socket
import ssl
import time
import gzip
import wbetools
from pathlib import Path

headers = {
    "Connection":"keep-alive",
    "User-Agent":"kaizoku",
    "Accept-Encoding":"gzip"
}
cache={}

MAX_AGE = re.compile(r'max-age\s*=\s*"?(\d+)"?', re.ASCII)

def parse_cache_control(value):
    """Seconds to cache for, or None if this response must not be cached.

    Only `no-store` and `max-age=N` are understood; any other directive means
    we don't cache. `no-store` wins wherever it appears in the list.
    """
    max_age = None
    for directive in value.split(","):
        directive = directive.strip().casefold()
        if not directive:
            continue
        if directive == "no-store":
            return None
        match = MAX_AGE.fullmatch(directive)
        if not match:
            return None
        max_age = int(match.group(1))
    return max_age


class URL:
    def __init__(self, url=None):
        self.socket = None
        self.socket_host = None
        self.redirect_count = 0
        self.url = url
        try:
            assert url != None
            self.scheme, url = url.split(":", 1)
            assert self.scheme in ["http", "https","file","data","view-source","about"]

            if self.scheme in ["https","http","file"]:
                _,url = url.split("//", 1)
                if "/" not in url:
                    url = url + "/"
                self.host, url = url.split("/", 1)
                self.path = "/" + url
            elif self.scheme == "data":
                self.host , self.path = url.split (",",1)
            elif self.scheme == "view-source":
                self.view_source_url = url
            elif self.scheme == "about":
                # `blank` is the only about: page we know how to render.
                assert url == "blank"
                self.host, self.port, self.path = None, None, url
                return

            if self.scheme == "http" or self.scheme == "view-source":
                self.port = 80
            elif self.scheme == "https":
                self.port = 443
            elif self.scheme == "file":
                assert Path(self.path).exists() and Path(self.path).is_file()

            if self.scheme != "view-source" and ":" in self.host:
                self.host, port = self.host.split(":", 1)
                self.port = int(port)

        except:
            self.fallback_request()

    def fallback_request(self):
        print("Malformed URL found, falling back to about:blank.")
        self.__init__("about:blank")

    def request(self, additional_headers=headers):
        if self.redirect_count >= NO_OF_ALLOWED_REDIRECTS:
            self.fallback_request()
        if self.scheme == "about":
            return ""
        elif self.scheme == "file":
            with open(self.path, "r") as file:
                content = file.read()
                return content
        elif self.scheme == "data":
            return self.path
        elif self.scheme == "view-source":
            print('view-source mode on')
            print(self.view_source_url)
            new_url = URL(self.view_source_url)
            return new_url.request(headers)

        content = None
        entry = cache.get(self.url)
        if entry != None:
            if time.time() < entry["expires_at"]:
                print("Cache hit:", self.url)
                content = entry["content"]
            else:
                print("Cache expired:", self.url)
                del cache[self.url]

        if content == None:
            if self.socket and self.socket_host == self.host:
                s = self.socket
            else:
                s = socket.socket(
                    family=socket.AF_INET,
                    type=socket.SOCK_STREAM,
                    proto=socket.IPPROTO_TCP,
                )
                s.connect((self.host, self.port))
                if self.scheme == "https":
                    ctx = ssl.create_default_context()
                    s = ctx.wrap_socket(s, server_hostname=self.host)

                self.socket = s
                self.socket_host = self.host

            request = "GET {} HTTP/1.1\r\n".format(self.path)
            request += "Host: {}\r\n".format(self.host)
            for header,value in additional_headers.items():
                request += "{}: {}\r\n".format(header,value)
            request += "\r\n"

            s.send(request.encode("utf8"))
            response = s.makefile("rb")

            statusline = response.readline().decode("utf8")
            version, status, explanation = statusline.split(" ", 2)

            response_headers = {}
            while True:
                line = response.readline().decode("utf8")
                if line == "\r\n":
                    break
                header, value = line.split(":", 1)
                response_headers[header.casefold()] = value.strip()


            print("Status:", status)
            print("Headers:")
            for k, v in response_headers.items():
                print(f"{k}: {v}")

            if int(status)>=300 and int(status)<400:
                redirect_url = response_headers['location']
                print(f"Redirecting to {redirect_url} \n\n")
                new_url = URL(response_headers["location"] if redirect_url[0] != '/' else f"{self.scheme}://{self.host}{redirect_url}")
                new_url.redirect_count = self.redirect_count + 1
                return new_url.request(headers)
            else:
                self.redirect_count=0

            if "transfer-encoding" in response_headers.keys() and response_headers["transfer-encoding"] == "chunked":
                body = b""
                while True:
                    size = int(response.readline(), 16)  
                    if size == 0:
                        response.readline()               
                        break
                    body += response.read(size)          
                    response.readline()                   
                    content = gzip.decompress(body)
            else:
                content_length = int(response_headers.get("content-length", 0))
                content = response.read(content_length)
                if "content-encoding" in response_headers.keys() and response_headers["content-encoding"] == "gzip":
                    content = gzip.decompress(content)
            content = content.decode("utf8")
            response.close()

            if 200 <= int(status) < 300 and 'cache-control' in response_headers:
                max_age = parse_cache_control(response_headers["cache-control"])
                if max_age:
                    cache[self.url] = {
                        'content' : content,
                        'expires_at' : time.time() + max_age,
                    }

        return content

    @wbetools.js_hide
    def __repr__(self):
        return "URL(scheme={}, host={}, port={}, path={!r})".format(
            self.scheme, self.host, self.port, self.path)

def show(body):
    in_tag = False
    parsed_body = ""
    for c in body:
        if c == "<":
            in_tag = True
        elif c == ">":
            in_tag = False
        elif not in_tag:
            parsed_body += c

    parsed_body = parsed_body.replace("&lt;", "<")
    parsed_body = parsed_body.replace("&gt;", '>')
    print(parsed_body)

def load(url):
    body = url.request(headers)
    if url.scheme == "view-source":
        print(body)
    else:
        show(body)

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        if sys.argv[1] == "loop":
            while True:
                url_input = input("Enter URL (or 'q' to quit): ")
                if url_input.lower() == 'q':
                    break
                load(URL(url_input))
        else:
            load(URL(sys.argv[1]))
    else:
        load(URL(""))
