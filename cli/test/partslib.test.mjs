import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const cli = join(here, "..", "partslib.mjs");

async function withServer(t, respond) {
  const requests = [];
  const server = createServer(async (request, response) => {
    const chunks = [];
    for await (const chunk of request) chunks.push(chunk);
    const text = Buffer.concat(chunks).toString("utf8");
    const body = text ? JSON.parse(text) : undefined;
    requests.push({ method: request.method, url: request.url, body });
    const [status, payload] = respond(request, body);
    response.writeHead(status, { "content-type": "application/json" });
    response.end(JSON.stringify(payload));
  });

  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => new Promise((resolve) => server.close(resolve)));

  return {
    url: `http://127.0.0.1:${server.address().port}`,
    requests,
  };
}

function run(args, url) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [cli, ...args], {
      env: { ...process.env, PARTSLIB_URL: url },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => {
      stdout += chunk;
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk;
    });
    child.on("error", reject);
    child.on("close", (code) => resolve({ code, stdout, stderr }));
  });
}

test("add posts an inline JSON payload", async (t) => {
  const { url, requests } = await withServer(t, () => [201, { capacitor: { pn: "C-1" } }]);

  const result = await run(
    ["capacitor", "add", '{"pn":"C-1","capacitance_f":"100n"}'],
    url,
  );

  assert.equal(result.code, 0);
  assert.deepEqual(JSON.parse(result.stdout), { capacitor: { pn: "C-1" } });
  assert.deepEqual(requests[0], {
    method: "POST",
    url: "/capacitor/add",
    body: { pn: "C-1", capacitance_f: "100n" },
  });
});

test("--set types numeric values and keeps strings", async (t) => {
  const { url, requests } = await withServer(t, () => [201, { resistor: {} }]);

  const result = await run(
    [
      "resistor",
      "add",
      "--set",
      "pn=R-1",
      "--set",
      "value=10k",
      "--set",
      "power_w=0.1",
    ],
    url,
  );

  assert.equal(result.code, 0);
  assert.deepEqual(requests[0].body, {
    pn: "R-1",
    value: "10k",
    power_w: 0.1,
  });
});

test("--file reads the payload from disk", async (t) => {
  const directory = await mkdtemp(join(tmpdir(), "partslib-"));
  const file = join(directory, "part.json");
  await writeFile(file, '{"pn":"P-1","description":"Buck"}', "utf8");
  t.after(() => rm(directory, { recursive: true }));

  const { url, requests } = await withServer(t, () => [201, { part: { pn: "P-1" } }]);
  const result = await run(["part", "add", "--file", file], url);

  assert.equal(result.code, 0);
  assert.deepEqual(requests[0].body, { pn: "P-1", description: "Buck" });
});

test("filter posts to the resource and prints the response", async (t) => {
  const { url, requests } = await withServer(t, () => [200, { parts: [] }]);

  const result = await run(["part", "filter", '{"type":"capacitor"}'], url);

  assert.equal(result.code, 0);
  assert.deepEqual(JSON.parse(result.stdout), { parts: [] });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "/part/filter");
});

test("get and update address a single part", async (t) => {
  const { url, requests } = await withServer(t, () => [200, { part: {} }]);

  await run(["part", "get", "P-1"], url);
  await run(["part", "update", "P-1", '{"mfn":"TI"}'], url);

  assert.deepEqual(
    requests.map((request) => [request.method, request.url]),
    [
      ["GET", "/part/P-1"],
      ["PATCH", "/part/P-1"],
    ],
  );
});

test("delete reports the removed part", async (t) => {
  const { url, requests } = await withServer(t, () => [204, {}]);

  const result = await run(["capacitor", "delete", "C-1"], url);

  assert.equal(result.code, 0);
  assert.deepEqual(JSON.parse(result.stdout), {
    status: "deleted",
    resource: "capacitor",
    pn: "C-1",
  });
  assert.equal(requests[0].method, "DELETE");
  assert.equal(requests[0].url, "/capacitor/C-1");
});

test("an HTTP error exits 2 and prints the server payload", async (t) => {
  const { url } = await withServer(t, () => [400, { errors: { pn: ["Must not be empty."] } }]);

  const result = await run(["part", "add", '{"pn":""}'], url);

  assert.equal(result.code, 2);
  assert.deepEqual(JSON.parse(result.stderr), {
    errors: { pn: ["Must not be empty."] },
  });
});

test("kicad reads the library endpoints", async (t) => {
  const { url, requests } = await withServer(t, () => [
    200,
    [{ id: "1", name: "Resistors" }],
  ]);

  const result = await run(["kicad", "categories"], url);

  assert.equal(result.code, 0);
  assert.equal(requests[0].url, "/kicad-api/v1/categories.json");
});

test("schema prints the OpenAPI document", async (t) => {
  const document = { openapi: "3.1.0", paths: {} };
  const { url, requests } = await withServer(t, () => [200, document]);

  const result = await run(["schema"], url);

  assert.equal(result.code, 0);
  assert.deepEqual(JSON.parse(result.stdout), document);
  assert.deepEqual(requests, [
    { method: "GET", url: "/openapi.json", body: undefined },
  ]);
});

test("unknown commands exit 1", async (t) => {
  const { url } = await withServer(t, () => [200, {}]);

  const result = await run(["diode", "list"], url);

  assert.equal(result.code, 1);
  assert.match(result.stderr, /unknown resource/);
});
