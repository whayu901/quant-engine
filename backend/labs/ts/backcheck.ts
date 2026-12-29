// L9: webhook back-check. Responden ditanya lewat WhatsApp: "Benar Anda diwawancara tanggal ...? Balas YA atau TIDAK".
import { createServer } from "node:http";
import twilio from "twilio";

export type Hasil = "terkonfirmasi" | "dibantah" | "perlu_ditelepon";
export type Simpan = { sudahAda(id: string): Promise<boolean>; catat(id: string, h: Hasil): Promise<void> };

export function baca(teks: string): Hasil {
  const t = teks.trim().toLowerCase().replace(/[^a-z ]/g, "");
  if (/^(tidak|tdk|ga|gak|nggak|bukan|belum)\b/.test(t)) return "dibantah"; // cek penolakan DULU: "tidak, bukan ya"
  if (/^(ya|iya|benar|betul)\b/.test(t)) return "terkonfirmasi";
  return "perlu_ditelepon"; // ragu = manusia, bukan tebakan
}

export function server(cfg: { token: string; url: string; simpan: Simpan }) {
  return createServer(async (req, res) => {
    let isi = "";
    for await (const c of req) { isi += c; if (isi.length > 20_000) return void res.writeHead(413).end(); }
    const p = Object.fromEntries(new URLSearchParams(isi));
    // Tanpa cek ini, siapa pun yang tahu URL-mu bisa memalsukan jawaban responden.
    const sah = twilio.validateRequest(cfg.token, String(req.headers["x-twilio-signature"] ?? ""), cfg.url, p);
    if (!sah) return void res.writeHead(403).end();
    const id = p.MessageSid ?? "";
    if (!(await cfg.simpan.sudahAda(id))) await cfg.simpan.catat(id, baca(p.Body ?? "")); // webhook bisa dikirim ulang
    const balas = new twilio.twiml.MessagingResponse();
    balas.message("Terima kasih, jawaban Anda sudah kami catat.");
    res.writeHead(200, { "content-type": "text/xml" }).end(balas.toString());
  });
}
