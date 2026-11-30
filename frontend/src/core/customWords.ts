/** 全文选词 → 我的生词：手动填写释义并提交（走 core/api，不裸 fetch）。 */
import { api } from "./api";

export interface CustomWordInput {
  word: string;
  pos?: string;
  definition: string;
  exampleEn?: string;
  exampleCn?: string;
}

export interface CustomWordAdd {
  word: string;
  pos: string;
  definition: string;
  example_en: string;
  example_cn: string;
}

export interface CustomWordAddResp {
  id: number;
  word: string;
}

function clip(s: string, max: number): string {
  const t = s.replace(/\s+/g, " ").trim();
  return t.length > max ? t.slice(0, max) : t;
}

/** 字段按后端 WordIn 上限截断；释义必填（为空会触发服务端 AI enrich，这里直接给空由调用方拦截）。 */
export function buildCustomWordPayload(input: CustomWordInput): CustomWordAdd {
  return {
    word: clip(input.word, 64),
    pos: clip(input.pos ?? "", 64),
    definition: clip(input.definition, 256),
    example_en: clip(input.exampleEn ?? "", 512),
    example_cn: clip(input.exampleCn ?? "", 512),
  };
}

export async function addCustomWord(payload: CustomWordAdd): Promise<CustomWordAddResp> {
  return api<CustomWordAddResp>("/words/custom", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
