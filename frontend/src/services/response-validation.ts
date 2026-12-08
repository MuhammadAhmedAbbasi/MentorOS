import contracts from "../types/public-schemas.json";

type JsonSchema = {
  $ref?: string;
  type?: string | string[];
  properties?: Record<string, JsonSchema>;
  required?: string[];
  additionalProperties?: boolean | JsonSchema;
  items?: JsonSchema;
  anyOf?: JsonSchema[];
  enum?: unknown[];
  format?: string;
  minLength?: number;
  maxLength?: number;
  minItems?: number;
  maxItems?: number;
  minimum?: number;
  maximum?: number;
};

const schemas = contracts.schemas as Record<string, JsonSchema>;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const timestamp =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;

/** Validates the generated public contract subset, with finite recursion/work limits. */
export function validatePublicResponse(
  path: string,
  method: string,
  status: number,
  value: unknown,
): boolean {
  if (!path.startsWith("/") || path.startsWith("//") || path.includes("#"))
    return false;
  const segments = path.split("?")[0].split("/");
  const route = contracts.routes.find(
    (candidate) =>
      candidate.method === method.toUpperCase() &&
      candidate.status === status &&
      candidate.path.split("/").every((part, index, expected) => {
        if (expected.length !== segments.length) return false;
        return part.startsWith("{")
          ? uuid.test(segments[index] ?? "")
          : part === segments[index];
      }),
  );
  if (!route) return false;
  if (route.schema === null) return value === undefined;
  let remaining = 20_000;
  function valid(
    schema: JsonSchema,
    candidate: unknown,
    depth: number,
  ): boolean {
    if (--remaining < 0 || depth > 32) return false;
    if (schema.$ref) {
      const name = schema.$ref.replace("#/components/schemas/", "");
      const resolved = Object.hasOwn(schemas, name) ? schemas[name] : undefined;
      if (!resolved || !valid(resolved, candidate, depth + 1)) return false;
    }
    if (
      schema.anyOf &&
      !schema.anyOf.some((option) => valid(option, candidate, depth + 1))
    )
      return false;
    if (schema.enum && !schema.enum.some((option) => option === candidate))
      return false;
    const types = schema.type
      ? Array.isArray(schema.type)
        ? schema.type
        : [schema.type]
      : [];
    if (
      types.length &&
      !types.some((type) => {
        if (type === "null") return candidate === null;
        if (type === "array") return Array.isArray(candidate);
        if (type === "object")
          return (
            candidate !== null &&
            typeof candidate === "object" &&
            !Array.isArray(candidate)
          );
        if (type === "integer")
          return (
            typeof candidate === "number" && Number.isSafeInteger(candidate)
          );
        if (type === "number")
          return typeof candidate === "number" && Number.isFinite(candidate);
        return (
          (type === "string" || type === "boolean") && typeof candidate === type
        );
      })
    )
      return false;
    if (typeof candidate === "string") {
      const length = [...candidate].length;
      if (
        (schema.minLength !== undefined && length < schema.minLength) ||
        (schema.maxLength !== undefined && length > schema.maxLength)
      )
        return false;
      if (schema.format === "uuid" && !uuid.test(candidate)) return false;
      if (
        schema.format === "date-time" &&
        (!timestamp.test(candidate) || !Number.isFinite(Date.parse(candidate)))
      )
        return false;
      if (schema.format === "email" && !/^[^\s@]+@[^\s@]+$/.test(candidate))
        return false;
    }
    if (typeof candidate === "number") {
      if (
        !Number.isFinite(candidate) ||
        (schema.minimum !== undefined && candidate < schema.minimum) ||
        (schema.maximum !== undefined && candidate > schema.maximum)
      )
        return false;
      if (
        schema.format === "int32" &&
        (!Number.isInteger(candidate) ||
          candidate < -2147483648 ||
          candidate > 2147483647)
      )
        return false;
      if (schema.format === "int64" && !Number.isSafeInteger(candidate))
        return false;
    }
    if (Array.isArray(candidate)) {
      if (
        (schema.minItems !== undefined && candidate.length < schema.minItems) ||
        (schema.maxItems !== undefined && candidate.length > schema.maxItems)
      )
        return false;
      if (
        schema.items &&
        !candidate.every((item) => valid(schema.items!, item, depth + 1))
      )
        return false;
    } else if (candidate !== null && typeof candidate === "object") {
      const object = candidate as Record<string, unknown>;
      if (schema.required?.some((key) => !Object.hasOwn(object, key)))
        return false;
      for (const [key, item] of Object.entries(object)) {
        const property =
          schema.properties && Object.hasOwn(schema.properties, key)
            ? schema.properties[key]
            : undefined;
        if (property && !valid(property, item, depth + 1)) return false;
        if (!property && schema.additionalProperties === false) return false;
        if (
          !property &&
          typeof schema.additionalProperties === "object" &&
          !valid(schema.additionalProperties, item, depth + 1)
        )
          return false;
      }
    }
    return true;
  }
  try {
    return valid(route.schema as JsonSchema, value, 0);
  } catch {
    return false;
  }
}
