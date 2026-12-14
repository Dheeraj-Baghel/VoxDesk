const backend = "http://127.0.0.1:8766";
type Context = { params: Promise<{ endpoint: string }> };
async function proxy(req: Request, { params }: Context) {
  const { endpoint } = await params;
  const post = req.method === "POST";
  if (post ? !["chat", "call"].includes(endpoint) : endpoint !== "mode")
    return new Response(null, { status: 404 });
  const host = req.headers.get("host");
  if (
    !["127.0.0.1:3000", "localhost:3000"].includes(host || "") ||
    (post &&
      (req.headers.get("origin") !== "http://" + host ||
        !req.headers.get("content-type")?.startsWith("application/json")))
  )
    return new Response(null, { status: 403 });
  const body = post ? await req.text() : undefined;
  if (body && Buffer.byteLength(body) > 4096)
    return new Response(null, { status: 413 });
  try {
    const upstream = await fetch(backend + "/" + endpoint, {
      method: req.method,
      body,
      headers: { "Content-Type": "application/json", Origin: backend },
      cache: "no-store",
      signal: AbortSignal.timeout(45000),
    });
    if (!upstream.ok)
      return Response.json(
        { error: "Backend request failed" },
        { status: upstream.status },
      );
    return new Response(await upstream.text(), {
      headers: {
        "Content-Type": post ? "application/json" : "text/plain",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return Response.json({ error: "Backend offline" }, { status: 503 });
  }
}
export { proxy as GET, proxy as POST };
