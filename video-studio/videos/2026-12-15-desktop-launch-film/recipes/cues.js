// Read the film's sound cues (window.__cues in compositions/film.html) into recipes/cues.json,
// so recipes/sfx.py puts every click, key and whoosh on the frame the picture does it.
// Run after any timing change in film.html:  node recipes/cues.js <path to gsap.min.js>
// (gsap 3.15.0, the version index.html loads; `npm i gsap@3.15.0` in any scratch folder gives one).
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const VIDEO = path.resolve(__dirname, "..");
const gsapPath = process.argv[2];
if (!gsapPath || !fs.existsSync(gsapPath)) {
  console.error("cues: pass the path to gsap.min.js (gsap 3.15.0)");
  process.exit(2);
}

(async () => {
  const film = fs.readFileSync(path.join(VIDEO, "compositions", "film.html"), "utf8");
  const inner = film.replace(/^[\s\S]*?<template>/, "").replace(/<\/template>[\s\S]*$/, "");
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.setContent("<!doctype html><html><body><script>window.__timelines = {};</script></body></html>");
  await page.addScriptTag({ path: gsapPath });
  // scripts inserted with innerHTML do not run, so add the markup first, then the script
  const script = inner.match(/<script>([\s\S]*)<\/script>/)[1];
  await page.evaluate((html) => { document.body.insertAdjacentHTML("beforeend", html); }, inner.replace(/<script>[\s\S]*<\/script>/, ""));
  await page.addScriptTag({ content: script });
  const out = await page.evaluate(() => ({ cues: window.__cues, lines: window.__lines, duration: window.__timelines.film.duration() }));
  await browser.close();
  if (errors.length || !out.cues) {
    console.error("cues: film.html failed to run:\n" + errors.join("\n"));
    process.exit(1);
  }
  out.cues.sort((a, b) => a.t - b.t);
  fs.writeFileSync(path.join(__dirname, "cues.json"), JSON.stringify(out, null, 1) + "\n");
  const kinds = {};
  out.cues.forEach((c) => (kinds[c.kind] = (kinds[c.kind] || 0) + 1));
  console.log(`cues: ${out.cues.length} cues, film timeline ${out.duration.toFixed(2)} s`, kinds);
})();
