#!/usr/bin/env node
// Thin REST client for the kicad-partslib catalogue API.
//
// The Django service exposes resistor, capacitor, microcontroller, regulator,
// inductor, connector and generic part CRUD APIs plus the KiCad HTTP library endpoints. This script is dependency-free so an
// agent (or a person) can add and inspect parts from a shell without a browser
// or an installed SDK. Every command prints JSON on stdout and exits non-zero
// on failure, which makes it safe to call from codemode's bash tool.

import { readFile } from "node:fs/promises";

const VERSION = "0.1.0";
const DEFAULT_URL = process.env.PARTSLIB_URL ?? "http://localhost:8000";
const RESOURCES = new Set([
  "part",
  "resistor",
  "capacitor",
  "microcontroller",
  "regulator",
  "inductor",
  "connector",
]);

const HELP = `partslib ${VERSION} - catalogue client for kicad-partslib

Usage:
  partslib <resource> <command> [payload] [options]
  partslib kicad <command> [argument]

Resources:
  part        generic part: the fields shared by every part type
  resistor    resistors, including value/power/tolerance/tempco
  capacitor   capacitors, including capacitance/voltage/dielectric
  microcontroller
              microcontrollers, including processor/memory/peripherals
  regulator   regulators, including topology/voltage/current/efficiency
  inductor    inductors, including inductance/current/DC resistance
  connector   connectors, including family/positions/pitch/mating part

Commands for every resource:
  add [json]              create a part
  list                    list everything in the resource
  filter [json]           exact-match filter
  get <pn>                read one part
  update <pn> [json]      PATCH the supplied fields
  replace <pn> [json]     PUT a full payload
  delete <pn>             delete the part and any type-specific row

KiCad library commands:
  kicad ping              validate the API root
  kicad categories        list the libraries KiCad shows
  kicad parts <id>        list the parts in a category
  kicad part <pn>         read the KiCad payload for one part

Interface:
  schema                  print the OpenAPI document for the catalogue API

Payload sources (in this order, each merged over the previous):
  a JSON argument after the command, --file <path>, piped stdin, --set key=value

Options:
  --url <url>             API base URL (default: ${DEFAULT_URL})
  --file <path>           read the JSON payload from a file
  --set <key>=<value>     set one field; values that parse as JSON are typed
  -h, --help              show this help
  --version               show the version

Examples:
  partslib capacitor add '{"pn":"C-1","capacitance_f":"100n","voltage_v":50}'
  partslib capacitor add --file /tmp/cap.json
  partslib part filter '{"type":"regulator"}'
  partslib part get C-0603-100N-50-X7R-10
  partslib part delete C-0603-100N-50-X7R-10
  partslib kicad categories
`;

function parseArgs(argv) {
  const options = {
    url: DEFAULT_URL,
    sets: [],
    file: null,
    help: false,
    version: false,
  };
  const positional = [];

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === "-h" || arg === "--help") {
      options.help = true;
    } else if (arg === "--version") {
      options.version = true;
    } else if (arg === "--url" || arg === "--file" || arg === "--set") {
      const value = argv[index + 1];
      if (value === undefined) {
        throw new Error(`${arg} needs a value`);
      }
      index += 1;
      if (arg === "--url") options.url = value;
      if (arg === "--file") options.file = value;
      if (arg === "--set") options.sets.push(value);
    } else if (arg.startsWith("--")) {
      throw new Error(`unknown option ${arg}`);
    } else {
      positional.push(arg);
    }
  }

  return { options, positional };
}

async function readStdin() {
  const chunks = [];
  for await (const chunk of process.stdin) {
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
}

function parseJson(text, source) {
  try {
    return JSON.parse(text);
  } catch (error) {
    throw new Error(`${source} is not valid JSON: ${error.message}`);
  }
}

function applySet(payload, pair) {
  const separator = pair.indexOf("=");
  if (separator <= 0) {
    throw new Error(`--set expects key=value, got ${JSON.stringify(pair)}`);
  }
  const key = pair.slice(0, separator);
  const raw = pair.slice(separator + 1);
  try {
    payload[key] = JSON.parse(raw);
  } catch {
    payload[key] = raw;
  }
  return payload;
}

async function resolvePayload(options, inline) {
  let payload = {};

  if (options.file !== null) {
    const text = await readFile(options.file, "utf8");
    const parsed = parseJson(text, options.file);
    if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error(`${options.file} must contain a JSON object`);
    }
    payload = { ...payload, ...parsed };
  }

  if (inline !== undefined) {
    const parsed = parseJson(inline, "payload");
    if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error("payload must be a JSON object");
    }
    payload = { ...payload, ...parsed };
  }

  if (inline === undefined && options.file === null && !process.stdin.isTTY) {
    const text = (await readStdin()).trim();
    if (text) {
      const parsed = parseJson(text, "stdin");
      if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
        throw new Error("stdin must contain a JSON object");
      }
      payload = { ...payload, ...parsed };
    }
  }

  for (const pair of options.sets) {
    applySet(payload, pair);
  }

  if (Object.keys(payload).length === 0) {
    throw new Error("no payload supplied; pass JSON, --file or --set");
  }

  return payload;
}

function endpoint(baseUrl, path) {
  return new URL(path.replace(/^\/+/, ""), baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`);
}

async function request(baseUrl, method, path, body) {
  const url = endpoint(baseUrl, path);
  let response;

  try {
    response = await fetch(url, {
      method,
      headers: body === undefined ? {} : { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    throw new Error(`cannot reach ${url}: ${error.message}`);
  }

  const text = await response.text();
  let data = {};

  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { body: text };
    }
  }

  return { ok: response.ok, status: response.status, data };
}

function print(value) {
  process.stdout.write(`${JSON.stringify(value, null, 2)}\n`);
}

function requireArgument(positional, index, usage) {
  const value = positional[index];
  if (value === undefined) {
    throw new Error(`missing argument; usage: ${usage}`);
  }
  return value;
}

async function resourceCommand(resource, command, positional, options) {
  if (!RESOURCES.has(resource)) {
    throw new Error(
      `unknown resource ${resource}; expected part, resistor, capacitor, microcontroller, regulator, inductor or connector`,
    );
  }

  const pathFor = (suffix) => `${resource}/${suffix}`;
  const payload = (index) => resolvePayload(options, positional[index]);

  switch (command) {
    case "add": {
      const result = await request(options.url, "POST", pathFor("add"), await payload(2));
      return { result, success: () => result.data };
    }
    case "list": {
      const result = await request(options.url, "GET", pathFor("list"));
      return { result, success: () => result.data };
    }
    case "filter": {
      const result = await request(
        options.url,
        "POST",
        pathFor("filter"),
        await payload(2),
      );
      return { result, success: () => result.data };
    }
    case "get": {
      const pn = requireArgument(positional, 2, `${resource} get <pn>`);
      const result = await request(
        options.url,
        "GET",
        pathFor(encodeURIComponent(pn)),
      );
      return { result, success: () => result.data };
    }
    case "update": {
      const pn = requireArgument(positional, 2, `${resource} update <pn> [json]`);
      const result = await request(
        options.url,
        "PATCH",
        pathFor(encodeURIComponent(pn)),
        await payload(3),
      );
      return { result, success: () => result.data };
    }
    case "replace": {
      const pn = requireArgument(positional, 2, `${resource} replace <pn> [json]`);
      const result = await request(
        options.url,
        "PUT",
        pathFor(encodeURIComponent(pn)),
        await payload(3),
      );
      return { result, success: () => result.data };
    }
    case "delete": {
      const pn = requireArgument(positional, 2, `${resource} delete <pn>`);
      const result = await request(
        options.url,
        "DELETE",
        pathFor(encodeURIComponent(pn)),
      );
      return {
        result,
        success: () => ({ status: "deleted", resource, pn }),
      };
    }
    default:
      throw new Error(`unknown ${resource} command ${command}; see --help`);
  }
}

async function schemaCommand(options) {
  const result = await request(options.url, "GET", "openapi.json");
  return { result, success: () => result.data };
}

async function kicadCommand(command, positional, options) {
  switch (command) {
    case "ping": {
      const result = await request(options.url, "GET", "kicad-api/v1/");
      return { result, success: () => result.data };
    }
    case "categories": {
      const result = await request(options.url, "GET", "kicad-api/v1/categories.json");
      return { result, success: () => result.data };
    }
    case "parts": {
      const category = requireArgument(positional, 2, "kicad parts <category-id>");
      const result = await request(
        options.url,
        "GET",
        `kicad-api/v1/parts/category/${encodeURIComponent(category)}.json`,
      );
      return { result, success: () => result.data };
    }
    case "part": {
      const pn = requireArgument(positional, 2, "kicad part <pn>");
      const result = await request(
        options.url,
        "GET",
        `kicad-api/v1/parts/${encodeURIComponent(pn)}.json`,
      );
      return { result, success: () => result.data };
    }
    default:
      throw new Error(`unknown kicad command ${command}; see --help`);
  }
}

async function main(argv) {
  const { options, positional } = parseArgs(argv);

  if (options.help) {
    process.stdout.write(HELP);
    return 0;
  }
  if (options.version) {
    process.stdout.write(`${VERSION}\n`);
    return 0;
  }

  const [domain, command] = positional;
  if (domain === undefined) {
    process.stderr.write(HELP);
    return 1;
  }
  if (domain !== "schema" && command === undefined) {
    process.stderr.write(HELP);
    return 1;
  }

  let invocation;
  if (domain === "schema") {
    invocation = await schemaCommand(options);
  } else if (domain === "kicad") {
    invocation = await kicadCommand(command, positional, options);
  } else {
    invocation = await resourceCommand(domain, command, positional, options);
  }

  const { result } = invocation;
  if (!result.ok) {
    process.stderr.write(`${JSON.stringify(result.data, null, 2)}\n`);
    return 2;
  }

  print(invocation.success());
  return 0;
}

try {
  process.exitCode = await main(process.argv.slice(2));
} catch (error) {
  process.stderr.write(`${error.message}\n`);
  process.exitCode = 1;
}
