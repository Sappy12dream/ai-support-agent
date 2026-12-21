import { NextRequest, NextResponse } from "next/server";

async function proxy(request: NextRequest, context: { params: Promise<{path: string[]}> }) {
  const {path} = await context.params;
  const route = path.map(encodeURIComponent).join("/");
  const target = (process.env.API_URL || "http://127.0.0.1:8000") + "/" + route;
  const headers = new Headers({"Content-Type": "application/json"});
  const token = request.headers.get("authorization");
  if (token) headers.set("Authorization", token);
  try {
    const response = await fetch(target, {
      method: request.method,
      headers,
      body: request.method === "POST" ? await request.text() : undefined,
      cache: "no-store",
    });
    return new NextResponse(await response.text(), {status: response.status, headers: {"Content-Type": "application/json"}});
  } catch {
    return NextResponse.json({detail: "The support API is unavailable."}, {status: 503});
  }
}
export const GET = proxy;
export const POST = proxy;
