#!/usr/bin/env node
// Hâkimiyet Atölyesi soru bankasını denetler: docs/ogrenme/sorular.json
// - biçim (kimlik, ünite, tür, üç ipucu, boşluk sorusunda cevap şıklarda)
// - her kaynak alıntısı belirtilen dosyada aynen geçiyor mu (doküman koddan koptu mu?)
// Kullanım: node tools/ogrenme-kontrol.mjs [depo kökü]
import { readFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';

const kok = resolve(process.argv[2] || '.');
const yol = join(kok, 'docs/ogrenme/sorular.json');
const banka = JSON.parse(readFileSync(yol, 'utf8'));
const TURLER = new Set(['yaz', 'bosluk', 'bozarak', 'senaryo', 'mulakatci']);
const uniteler = new Set(banka.uniteler.map(u => u.id));
const hatalar = [];
const kimlikler = new Set();
const dosyaOnbellek = new Map();
const oku = d => {
  if (!dosyaOnbellek.has(d)) dosyaOnbellek.set(d, existsSync(join(kok, d)) ? readFileSync(join(kok, d), 'utf8') : null);
  return dosyaOnbellek.get(d);
};

for (const s of banka.sorular) {
  const h = m => hatalar.push(`${s.id}: ${m}`);
  if (kimlikler.has(s.id)) h('kimlik tekrar ediyor');
  kimlikler.add(s.id);
  if (!uniteler.has(s.unite)) h(`bilinmeyen ünite ${s.unite}`);
  if (!TURLER.has(s.tur)) h(`bilinmeyen tür ${s.tur}`);
  if (!s.soru || !s.cevap) h('soru ya da cevap boş');
  if (!Array.isArray(s.anahtar) || !s.anahtar.length) h('anahtar nokta yok');
  if (!Array.isArray(s.ipuclari) || s.ipuclari.length !== 3) h('üç ipucu olmalı');
  if (s.tur === 'bosluk' && !(s.secenekler || []).includes(s.cevap)) h('boşluk cevabı şıklarda yok');
  if (!Array.isArray(s.kaynak) || !s.kaynak.length) h('kaynak yok');
  for (const k of s.kaynak || []) {
    const metin = oku(k.dosya);
    if (metin === null) h(`kaynak dosyası yok: ${k.dosya}`);
    else if (!metin.includes(k.alinti)) h(`kaynak koptu: ${k.dosya} içinde "${k.alinti}" bulunamadı`);
  }
}

const sayac = {};
for (const s of banka.sorular) sayac[s.unite] = (sayac[s.unite] || 0) + 1;
console.log(`${banka.ad}: ${banka.sorular.length} soru, ${uniteler.size} ünite`);
for (const u of banka.uniteler) console.log(`  ${u.id} ${u.ad}: ${sayac[u.id] || 0}`);
if (hatalar.length) {
  console.error(`\n${hatalar.length} sorun:`);
  for (const m of hatalar) console.error('  - ' + m);
  process.exit(1);
}
console.log('Tüm kaynak alıntıları yerinde.');
