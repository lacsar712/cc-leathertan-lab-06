# -*- coding: utf-8 -*-
from __future__ import annotations
import os
from litestar import Litestar, Request, Response, route
from litestar.exceptions import HTTPException
import uvicorn
from http_core import boot, handle

PORT = int(os.environ.get("LEATHERTAN_PORT") or "14600")


@route(["/", "/{path:path}"], http_method=["GET", "POST"])
async def all_routes(request: Request, path: str = "") -> Response:
    full = "/" + (path or "").lstrip("/")
    if request.url.query:
        full += "?" + str(request.url.query)
    body = None
    if request.method == "POST":
        try:
            body = await request.json()
        except Exception:
            body = {}
    cookies = dict(request.cookies)
    headers = {k: v for k, v in request.headers.items()}
    st, b, ct, set_c, del_c, redir = handle(request.method, full, body, cookies, headers)
    if redir:
        return Response(content=b"", status_code=302, headers={"Location": redir})
    headers_out = {}
    media = ct
    resp = Response(content=b, status_code=st, media_type=media, headers=headers_out)
    if set_c:
        resp.set_cookie(key=set_c[0], value=set_c[1], httponly=True, path="/", max_age=12 * 3600)
    if del_c:
        resp.delete_cookie(del_c, path="/")
    return resp


def create_app() -> Litestar:
    boot()
    return Litestar(route_handlers=[all_routes])


def main() -> None:
    uvicorn.run(create_app(), host="0.0.0.0", port=PORT, log_level="info")


if __name__ == "__main__":
    main()
