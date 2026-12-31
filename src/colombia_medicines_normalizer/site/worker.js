// Runs the normalizer apart from the page, so the page never freezes.
//
// It starts Python (Pyodide), unpacks the package and reads the lists once. Then it
// answers each message {id, text} with {id, json, shown}: every datum as JSON, and the
// lines that `colnorm normalize` prints.

import { loadPyodide } from "./pyodide/pyodide.mjs";

const step = (name) => self.postMessage({ step: name });
const failed = (error) =>
  self.postMessage({ failed: String(error?.message ?? error) });

const WASM = "pyodide.asm.wasm";
const download = self.fetch.bind(self);

async function fetchOk(url) {
  const response = await download(url);
  if (!response.ok) {
    throw new Error(`${url}: HTTP ${response.status}`);
  }
  return response;
}

// The site has the largest file of Pyodide compressed. Pyodide asks for the plain one.
async function unpacked(url) {
  const bytes = new Uint8Array(await (await fetchOk(`${url}.gz`)).arrayBuffer());
  let stream = new Blob([bytes]).stream();
  // A server may send the file already unpacked; packed data starts 1f 8b.
  if (bytes[0] === 0x1f && bytes[1] === 0x8b) {
    stream = stream.pipeThrough(new DecompressionStream("gzip"));
  }
  return new Response(stream, { headers: { "Content-Type": "application/wasm" } });
}

self.fetch = (resource, options) => {
  const url = String(resource?.url ?? resource);
  if (!url.endsWith(WASM)) {
    return download(resource, options);
  }
  const response = unpacked(url);
  response.catch(failed); // Pyodide does not say when this file fails: it waits.
  return response;
};

async function start() {
  step("download");
  const packed = fetchOk("normalizer.zip").then((response) => response.arrayBuffer());
  const [python, code] = await Promise.all([loadPyodide(), packed]);
  step("lists");
  python.unpackArchive(code, "zip"); // In the working folder, where Python looks.
  const normalizer = python.pyimport("colombia_medicines_normalizer.normalizer");
  const output = python.pyimport("colombia_medicines_normalizer.output");
  normalizer.normalize(""); // Reads the lists.
  return (text) => {
    const read = normalizer.normalize(text);
    try {
      return { json: output.as_json(read), shown: output.show(read) };
    } finally {
      read.destroy();
    }
  };
}

const started = start();
started.then(() => step("ready"), failed);

self.addEventListener("message", async ({ data: { id, text } }) => {
  try {
    const read = await started;
    self.postMessage({ id, ...read(text) });
  } catch (error) {
    self.postMessage({ id, error: String(error?.message ?? error) });
  }
});
