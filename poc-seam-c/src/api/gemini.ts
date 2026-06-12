import { GoogleGenAI, Type } from '@google/genai';
import type { FunctionDeclaration } from '@google/genai';
import type { GeminiSuggestion } from '../types.ts';
import { AVAILABLE_SKILL_IDS } from '../types.ts';

const SYSTEM_INSTRUCTION =
  'You are the GeminiSuggester studio. You translate natural-language requests into a ' +
  'select_skills tool call. Only the six skill IDs listed are valid. If the user\'s request ' +
  'matches one or more IDs clearly, return them with high confidence (>= 0.7). If the request ' +
  'is vague or could map to multiple distinct skill sets, return confidence below 0.6 — the ' +
  'system will treat this as ambiguous and ask the user to clarify. Never invent IDs that are ' +
  'not in the listed set.';

const SELECT_SKILLS_FN: FunctionDeclaration = {
  name: 'select_skills',
  description: 'Select one or more mock skills from the SkillCatalog by their IDs.',
  parameters: {
    type: Type.OBJECT,
    properties: {
      ids: {
        type: Type.ARRAY,
        items: { type: Type.STRING },
        description:
          'List of skill IDs to select. Available IDs: rag_basic, rag_advanced, kg_extract, ' +
          'kg_visualize, doc_summarize, doc_qna.',
      },
      confidence: {
        type: Type.NUMBER,
        description:
          'Confidence (0.0–1.0) that the selected IDs correctly match the user\'s intent. ' +
          'Lower this if the user\'s intent is unclear.',
      },
    },
    required: ['ids', 'confidence'],
  },
};

const CONFIDENCE_THRESHOLD = 0.6;

function ambiguous(rawText: string, reason: string): GeminiSuggestion {
  return { ids: [], confidence: 0, rawText, isAmbiguous: true, ambiguousReason: reason };
}

export async function callGemini(userText: string): Promise<GeminiSuggestion> {
  const ai = new GoogleGenAI({ apiKey: import.meta.env.VITE_GEMINI_API_KEY as string });

  const response = await ai.models.generateContent({
    model: 'gemini-3.5-flash',
    contents: userText,
    config: {
      tools: [{ functionDeclarations: [SELECT_SKILLS_FN] }],
      systemInstruction: SYSTEM_INSTRUCTION,
      thinkingConfig: { thinkingBudget: 0 },
    },
  });

  const parts = response.candidates?.[0]?.content?.parts ?? [];
  const functionCalls = parts.filter((p: { functionCall?: unknown }) => p.functionCall != null);

  if (functionCalls.length === 0) return ambiguous(userText, 'no_function_call');
  if (functionCalls.length > 1) return ambiguous(userText, 'multiple_function_calls');

  const fc = functionCalls[0].functionCall as { name: string; args: Record<string, unknown> };
  if (fc.name !== 'select_skills') return ambiguous(userText, 'unexpected_function_name');

  const args = fc.args ?? {};
  const rawIds = args.ids;
  const confidence = typeof args.confidence === 'number' ? args.confidence : 0;

  if (!Array.isArray(rawIds)) return ambiguous(userText, 'malformed_args');
  const ids = rawIds.filter((x): x is string => typeof x === 'string');
  if (ids.length === 0) return ambiguous(userText, 'no_skills_selected');

  const invalid = ids.filter(id => !AVAILABLE_SKILL_IDS.includes(id));
  if (invalid.length > 0) return ambiguous(userText, `invalid_id_returned: ${invalid.join(',')}`);

  if (confidence < CONFIDENCE_THRESHOLD) {
    return ambiguous(userText, `confidence below threshold (${confidence.toFixed(2)} < ${CONFIDENCE_THRESHOLD})`);
  }

  return { ids, confidence, rawText: userText, isAmbiguous: false };
}
