import { readFileSync } from "node:fs";
import { request } from "node:https";
import { Readable } from "node:stream";

const read = name => readFileSync(new URL(name, import.meta.url), "utf8");
const ca = read("ca.pem");
const port = Number(read("port").trim());
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error("Invalid emulator port");
}

const credentials = read("credentials");
for (const key of ["aws_access_key_id", "aws_secret_access_key"]) {
  const match = credentials.match(new RegExp(`^${key}\\s*=\\s*(\\S+)$`, "m"));
  if (!match) throw new Error(`Missing emulator credential: ${key}`);
  process.env[key.toUpperCase()] = match[1];
}
delete process.env.AWS_SESSION_TOKEN;
process.env.AWS_EC2_METADATA_DISABLED = "true";

// Keep the signed Host and path, but never resolve the AWS hostname or follow redirects.
globalThis.fetch = async req => {
  const url = new URL(req.url);
  if (url.protocol !== "https:") throw new Error("Expected an HTTPS SDK request");
  const data = Buffer.from(await req.arrayBuffer());
  const headers = Object.fromEntries(req.headers);
  headers.host = url.host;
  headers["content-length"] = String(data.length);
  return new Promise((resolve, reject) => {
    const call = request({
      hostname: "127.0.0.1", port, ca, servername: "", agent: false,
      rejectUnauthorized: true,
      method: req.method, path: url.pathname + url.search, headers, signal: req.signal,
    }, res => {
      const status = res.statusCode;
      console.log(`EMULATOR_HTTP ${status}`);
      const empty = req.method === "HEAD" || [204, 205, 304].includes(status);
      if (empty) res.resume();
      resolve(new Response(empty ? null : Readable.toWeb(res), { status, headers: res.headers }));
    });
    call.on("error", reject);
    call.setTimeout(15000, () => call.destroy(new Error("AWS Emulator timeout")));
    call.end(data);
  });
};
process.env.EMELA_EMULATOR_READY = "1";
