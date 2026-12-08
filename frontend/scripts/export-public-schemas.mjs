import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { format } from "prettier";

const source = new URL("../../docs/backend-openapi.json", import.meta.url);
const target = new URL("../src/types/public-schemas.json", import.meta.url);
const spec = JSON.parse(await readFile(source, "utf8"));
const routes = [];
const methods = new Set([
  "get",
  "post",
  "patch",
  "put",
  "delete",
  "options",
  "head",
]);
for (const [path, item] of Object.entries(spec.paths)) {
  for (const [method, operation] of Object.entries(item)) {
    if (!methods.has(method)) continue;
    for (const [status, response] of Object.entries(operation.responses)) {
      if (!/^2\d\d$/.test(status)) continue;
      const content = Object.values(response.content ?? {});
      if (content.length > 1)
        throw new Error(
          "Review multiple public response media schemas before exporting.",
        );
      routes.push({
        path,
        method: method.toUpperCase(),
        status: Number(status),
        schema: content[0]?.schema ?? null,
      });
    }
  }
}

// Fail during generation when the public spec outgrows the supported schema subset.
const supported = new Set([
  "$ref",
  "type",
  "properties",
  "required",
  "additionalProperties",
  "items",
  "anyOf",
  "enum",
  "format",
  "minLength",
  "maxLength",
  "minItems",
  "maxItems",
  "minimum",
  "maximum",
  "description",
  "writeOnly",
]);
function inspect(schema) {
  if (!schema || typeof schema !== "object" || Array.isArray(schema))
    throw new Error("Unsupported public schema.");
  for (const key of Object.keys(schema))
    if (!supported.has(key))
      throw new Error(`Unsupported public schema keyword: ${key}`);
  if (
    schema.format &&
    !["uuid", "date-time", "email", "int32", "int64"].includes(schema.format)
  )
    throw new Error(`Unsupported public format: ${schema.format}`);
  if (schema.$ref && !schema.$ref.startsWith("#/components/schemas/"))
    throw new Error("Only local component references are supported.");
  for (const child of Object.values(schema.properties ?? {})) inspect(child);
  if (schema.items) inspect(schema.items);
  for (const child of schema.anyOf ?? []) inspect(child);
  if (
    schema.additionalProperties &&
    typeof schema.additionalProperties === "object"
  )
    inspect(schema.additionalProperties);
}
for (const schema of Object.values(spec.components.schemas)) inspect(schema);
for (const route of routes) if (route.schema) inspect(route.schema);
const artifact = {
  source: "docs/backend-openapi.json",
  version: 1,
  schemas: spec.components.schemas,
  routes,
};
await writeFile(
  target,
  await format(JSON.stringify(artifact), { parser: "json" }),
);
console.log(
  `Exported ${routes.length} public response contracts to ${fileURLToPath(target)}`,
);
