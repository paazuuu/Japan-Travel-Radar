import { NextResponse, type NextRequest } from "next/server";
import { adminConfigured, isAdmin } from "./lib/adminAuth";

export const config = { matcher: ["/admin", "/admin/:path*"] };

export function middleware(request: NextRequest) {
  if (isAdmin(request.headers.get("authorization"))) return NextResponse.next();
  if (!adminConfigured()) {
    return new NextResponse("ADMIN_API_KEY is not configured. Set it in .env and restart.", { status: 503 });
  }
  return new NextResponse("Login required", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="Travel Radar Admin", charset="UTF-8"' },
  });
}
