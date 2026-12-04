import { NextRequest, NextResponse } from "next/server";

const AGENT_URL =
  process.env.INTERNAL_AGENT_URL || "http://localhost:8000";

async function proxy(req: NextRequest) {
  const path = req.nextUrl.pathname.replace(/^\/api\/agent/, "");
  const search = req.nextUrl.search;
  const target = `${AGENT_URL}${path}${search}`;

  const headers = new Headers(req.headers);
  headers.delete("host");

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
      { error: `agent proxy error: ${err}` },
      { status: 502 }
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const DELETE = proxy;
export const PATCH = proxy;
