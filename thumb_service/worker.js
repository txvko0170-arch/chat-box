// سرویس کوچک عکس پروفایل برای «لیست کشویی» تلگرام.
//
// تلگرام برای نمایش عکس کنار هر نتیجه در لیست کشویی فقط آدرس عمومی
// (thumbnail_url) قبول می‌کند؛ فایل آپلودشده روی تلگرام آدرس عمومی ندارد.
// پس ربات عکس پروفایل را یک‌بار اینجا آپلود می‌کند و آدرس برگشتی را در
// دیتابیس کنار همان file_id نگه می‌دارد.
//
//   POST /upload      (هدر x-upload-key + بدنهٔ عکس) -> {"url": ".../t/<id>"}
//   GET  /t/<id>      همان عکس با کش طولانی
//
// عکس‌ها در R2 (binding: FILES) ذخیره می‌شوند.

const UPLOAD_KEY = "f0c9a1d4b7e24c8f9b3a6d5e1c7b8a94";
const MAX_BYTES = 2 * 1024 * 1024; // 2MB
const ALLOWED_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

function json(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}

function randomKey() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/" || url.pathname === "/health") {
      return json({ ok: true });
    }

    if (url.pathname === "/upload" && request.method === "POST") {
      if (request.headers.get("x-upload-key") !== UPLOAD_KEY) {
        return json({ error: "forbidden" }, 403);
      }

      const body = await request.arrayBuffer();
      if (!body.byteLength) return json({ error: "empty" }, 400);
      if (body.byteLength > MAX_BYTES) return json({ error: "too large" }, 413);

      const type = (request.headers.get("content-type") || "image/jpeg")
        .split(";")[0]
        .trim()
        .toLowerCase();
      if (!ALLOWED_TYPES.has(type)) return json({ error: "bad type" }, 415);

      const key = randomKey();
      await env.FILES.put(key, body, { httpMetadata: { contentType: type } });
      return json({ url: `${url.origin}/t/${key}` });
    }

    if (url.pathname.startsWith("/t/")) {
      const key = url.pathname.slice(3);
      if (!/^[0-9a-f]{32}$/.test(key)) return new Response("not found", { status: 404 });

      const object = await env.FILES.get(key);
      if (!object) return new Response("not found", { status: 404 });

      return new Response(object.body, {
        headers: {
          "content-type": object.httpMetadata?.contentType || "image/jpeg",
          "cache-control": "public, max-age=31536000, immutable",
        },
      });
    }

    return new Response("not found", { status: 404 });
  },
};
