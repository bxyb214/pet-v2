/** 词性下拉选项（新增生词 / 管理员修订词条共用）。空值表示不填。 */
export interface PosOption {
  value: string;
  label: string;
}

export const POS_OPTIONS: PosOption[] = [
  { value: "", label: "不填" },
  { value: "n.", label: "n. 名词" },
  { value: "v.", label: "v. 动词" },
  { value: "adj.", label: "adj. 形容词" },
  { value: "adv.", label: "adv. 副词" },
  { value: "prep.", label: "prep. 介词" },
  { value: "conj.", label: "conj. 连词" },
  { value: "pron.", label: "pron. 代词" },
  { value: "num.", label: "num. 数词" },
  { value: "art.", label: "art. 冠词" },
  { value: "int.", label: "int. 感叹词" },
  { value: "det.", label: "det. 限定词" },
  { value: "aux.", label: "aux. 助动词" },
  { value: "phr.", label: "phr. 短语" },
];

/** 已有词条可能存的是 n / v/n 这类写法：把当前值补进选项，避免编辑时被清空。 */
export function posOptionsWith(current: string): PosOption[] {
  if (!current || POS_OPTIONS.some((o) => o.value === current)) return POS_OPTIONS;
  return [...POS_OPTIONS, { value: current, label: current }];
}
