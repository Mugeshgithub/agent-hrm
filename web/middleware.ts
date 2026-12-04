// "/" is two pages: the app's home for someone signed in, the product page for a visitor. The session cookie (set by the Python API,
// Starlette's "session", 12 hours) tells them apart. Only its presence is read here; the API still checks it on every request, so a stale
// or forged cookie gets the app, which then sends that person to /login as before.
import { NextRequest, NextResponse } from "next/server";

export function middleware(req: NextRequest) {
  if (!req.cookies.has("session")) return NextResponse.rewrite(new URL("/site", req.url));
  return NextResponse.next();
}

export const config = { matcher: "/" };
