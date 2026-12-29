import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import twilio from "twilio";
import { baca, server, type Hasil } from "./backcheck.ts";
import { bangun, Command } from "./graf.ts";

test("baca jawaban responden", () => {
  assert.equal(baca("Ya, benar"), "terkonfirmasi");
  assert.equal(baca("Tidak, bukan saya"), "dibantah");
  assert.equal(baca("siapa ini?"), "perlu_ditelepon");
});

test("webhook: tanda tangan wajib, kiriman ulang dicatat sekali", async () => {
  const db = new Map<string, Hasil>(); const token = "rahasia"; const url = "https://contoh.test/backcheck";
  const s = server({ token, url, simpan: { sudahAda: async (i) => db.has(i), catat: async (i, h) => void db.set(i, h) } }).listen(0);
  const alamat = `http://127.0.0.1:${(s.address() as AddressInfo).port}`; const p = { MessageSid: "SM1", Body: "tidak" };
  const kirim = (sig: string) => fetch(alamat, { method: "POST", headers: { "x-twilio-signature": sig }, body: new URLSearchParams(p) });
  const sig = twilio.getExpectedTwilioSignature(token, url, p);
  assert.equal((await kirim("palsu")).status, 403); assert.equal(db.size, 0);
  assert.equal((await kirim(sig)).status, 200); assert.equal((await kirim(sig)).status, 200);
  assert.deepEqual([...db], [["SM1", "dibantah"]]); s.close();
});

test("LangGraph.js berhenti menunggu manusia, lalu lanjut", async () => {
  const naskah = ["cek_gps", "selesai"]; const g = bangun(async () => naskah.shift() ?? "selesai");
  const cfg = { configurable: { thread_id: "R1042" } };
  await g.invoke({ id: "R1042" }, cfg);
  assert.deepEqual((await g.getState(cfg)).next, ["manusia"]);
  assert.equal((await g.invoke(new Command({ resume: "konfirmasi" }), cfg)).keputusan, "konfirmasi");
});
