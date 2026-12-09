const MAX_DEPTH = 12

function parseSchema(raw) {
  if (raw == null) return null
  if (typeof raw === 'string') {
    const text = raw.trim()
    if (!text) return null
    try {
      return JSON.parse(text)
    } catch {
      return null
    }
  }
  if (typeof raw === 'object') return raw
  return null
}

function mergeTypes(types) {
  const present = types.filter((type) => type != null)
  if (!present.length) return null
  const objects = present.filter((type) => type && typeof type === 'object' && type.Object)
  if (objects.length === present.length) {
    const object = {}
    for (const type of objects) Object.assign(object, type.Object)
    return { Object: object }
  }
  const first = JSON.stringify(present[0])
  if (present.every((type) => JSON.stringify(type) === first)) return present[0]
  return 'Any'
}

function convert(schema, depth) {
  if (depth > MAX_DEPTH) return 'Any'
  if (!schema || typeof schema !== 'object' || Array.isArray(schema)) return 'Any'
  if (typeof schema.$ref === 'string') return 'Any'
  if (Array.isArray(schema.allOf)) {
    return mergeTypes(schema.allOf.map((item) => convert(item, depth + 1))) ?? 'Any'
  }
  const union = schema.anyOf || schema.oneOf
  if (Array.isArray(union)) {
    return mergeTypes(union.map((item) => convert(item, depth + 1))) ?? 'Any'
  }

  const declared = Array.isArray(schema.type) ? schema.type : schema.type ? [schema.type] : []
  const types = declared.filter((type) => type !== 'null')
  if (types.length > 1) return 'Any'
  const type = types[0] || (schema.properties ? 'object' : undefined)
  if (type === 'string') return 'String'
  if (type === 'number' || type === 'integer') return 'Number'
  if (type === 'boolean') return 'Bool'
  if (type === 'null') return 'Null'
  if (type === 'array') {
    const items = schema.items && !Array.isArray(schema.items) ? schema.items : null
    return { Array: items ? convert(items, depth + 1) : 'Any' }
  }
  if (type === 'object' || schema.properties) {
    const properties = schema.properties && typeof schema.properties === 'object' ? schema.properties : {}
    const object = {}
    for (const [key, value] of Object.entries(properties)) {
      object[key] = convert(value, depth + 1) ?? 'Any'
    }
    return { Object: object }
  }
  return null
}

export function schemaToVariableTypeJson(raw) {
  const schema = parseSchema(raw)
  if (!schema || typeof schema !== 'object' || Array.isArray(schema)) return null
  return convert(schema, 0)
}
