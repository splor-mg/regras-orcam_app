export const RULE_NAME = /^[A-Za-z0-9][A-Za-z0-9_-]*$/

export function ruleNameError(
  nome: string,
  existentes: readonly string[],
): string | null {
  const valor = nome.trim()
  if (!RULE_NAME.test(valor)) {
    return 'Informe um nome de regra válido (letras, números, _ ou -).'
  }
  const repetido = existentes.some(
    (chave) => chave.toLowerCase() === valor.toLowerCase(),
  )
  if (repetido) {
    return `O nome ${valor} já existe neste pacote. Um pacote não pode ter regras com o mesmo nome.`
  }
  return null
}
