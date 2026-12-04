import { NextRequest, NextResponse } from "next/server";

const GATEWAY_URL =
  process.env.INTERNAL_GATEWAY_URL || "http://localhost:8080";
const GATEWAY_API_KEY = process.env.GATEWAY_API_KEY || "";

async function proxy(req: NextRequest) {
  const path = req.nextUrl.pathname.replace(/^\/api\/gw/, "");
  const search = req.nextUrl.search;
  const target = `${GATEWAY_URL}${path}${search}`;

  const headers = new Headers(req.headers);
  headers.delete("host");

  // Inject server-side API key for authenticated gateway endpoints
  if (GATEWAY_API_KEY && !headers.has("authorization")) {
    headers.set("Authorization", `Bearer ${GATEWAY_API_KEY}`);
  }

  try {
    const upstream = await fetch(target, {
      method: req.method,
      headers,
      body: req.body,
      // @ts-expect-error duplex required for streaming body
      duplex: "half",
    });

    const respHeaders = new Headers(upstream.headers);
    respHeaders.delete("transfer-encoding");

    return new NextResponse(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: respHeaders,
    });
  } catch (err) {
    return NextResponse.json(
      { error: `gateway proxy error: ${err}` },
      { status: 502 }
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const DELETE = proxy;
export const PATCH = proxy;
