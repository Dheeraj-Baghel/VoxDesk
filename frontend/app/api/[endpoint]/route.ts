import { cookies } from "next/headers";
const backend = process.env.BACKEND_URL || "http://127.0.0.1:8766";
type Context = { params: Promise<{ endpoint: string }> };
async function proxy(req: Request, { params }: Context) {
  const { endpoint } = await params;
  const post = req.method === "POST";
  if (
    post ? !["chat", "call", "reset"].includes(endpoint) : endpoint !== "mode"
  )
    return new Response(null, { status: 404 });
  const host = req.headers.get("host");
  const cloudHost = process.env.RENDER_EXTERNAL_HOSTNAME;
  const allowed = cloudHost
    ? host === cloudHost
    : ["127.0.0.1:3000", "localhost:3000", "127.0.0.1:3100", "localhost:3100"].includes(host || "");
  const origin = (cloudHost ? "https://" : "http://") + host;
  if (
    !allowed ||
    (post &&
      (req.headers.get("origin") !== origin ||
        !req.headers.get("content-type")?.startsWith("application/json")))
  )
    return new Response(null, { status: 403 });
  const body = post ? await req.text() : undefined;
  if (body && Buffer.byteLength(body) > 4096)
    return new Response(null, { status: 413 });
  try {
    const guest = (await cookies()).get("voxdesk_guest")?.value;
    const upstream = await fetch(backend + "/" + endpoint, {
      method: req.method,
      body,
      headers: {
        "Content-Type": "application/json",
        Origin: backend,
        ...(guest && /^[a-zA-Z0-9_-]{43}$/.test(guest)
          ? { Cookie: "voxdesk_guest=" + guest }
          : {}),
      },
      cache: "no-store",
      signal: AbortSignal.timeout(45000),
    });
    if (!upstream.ok)
      return Response.json(
        { error: "Backend request failed" },
        { status: upstream.status },
      );
    const session = upstream.headers.get("set-cookie");
    return new Response(await upstream.text(), {
      headers: {
        "Content-Type": post ? "application/json" : "text/plain",
        ...(session?.startsWith("voxdesk_guest=")
          ? { "Set-Cookie": cloudHost ? session + "; Secure" : session }
          : {}),
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return Response.json({ error: "Backend offline" }, { status: 503 });
  }
}
export { proxy as GET, proxy as POST };
