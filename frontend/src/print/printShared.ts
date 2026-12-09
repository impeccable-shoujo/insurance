/** S-6 打印导出的共享常量。 */
export const PRINT_ROOT_ID = 'print-root';

export const PRINT_DISCLAIMER =
  '本文件由「安心保」AI 顾问生成，仅供参考，不构成投保或理赔依据。保障责任、免责范围与理赔条件以保险条款及保险公司出具的正本文件为准。';

export function printDate(): string {
  const now = new Date();
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function formatMoneyValue(value: unknown): string {
  const amount = Number(value);
  return Number.isFinite(amount) ? amount.toLocaleString('zh-CN') : String(value ?? '');
}
