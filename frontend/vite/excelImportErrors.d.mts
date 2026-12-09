import type { Plugin } from 'vite'

export function patchExcelImport(code: string): string | null
export function excelImportErrors(): Plugin
export function excelImportOptimizer(): Plugin
