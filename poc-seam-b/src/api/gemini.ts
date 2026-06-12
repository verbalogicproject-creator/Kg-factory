import { GoogleGenAI } from '@google/genai';
import type { GeminiSuggestion } from '../types.ts';

const OPERATION_FUNCTIONS = [
  {
    name: 'load_studio',
    description: 'Load a studio into the active session so the user can work with it.',
    parameters: {
      type: 'object',
      properties: {
        studio_id: {
          type: 'string',
          description: "The identifier of the studio to load, e.g. 'rag-graph-pipeline', 'node-studio'.",
        },
        confidence: {
          type: 'number',
          description: 'Confidence level from 0.0 to 1.0 that this is the correct interpretation.',
        },
      },
      required: ['studio_id'],
    },
  },
  {
    name: 'unload_studio',
    description: 'Unload a currently loaded studio from the active session.',
    parameters: {
      type: 'object',
      properties: {
        studio_id: {
          type: 'string',
          description: 'The identifier of the studio to unload.',
        },
        confidence: {
          type: 'number',
          description: 'Confidence level from 0.0 to 1.0 that this is the correct interpretation.',
        },
      },
      required: ['studio_id'],
    },
  },
  {
    name: 'register_studio',
    description: 'Register a new studio with the SAG bus so it becomes available for loading.',
    parameters: {
      type: 'object',
      properties: {
        studio_id: {
          type: 'string',
          description: 'The identifier of the studio to register.',
        },
        namespace: {
          type: 'string',
          description: 'The SAG namespace (lowercase letters and underscores only) for this studio.',
        },
        confidence: {
          type: 'number',
          description: 'Confidence level from 0.0 to 1.0 that this is the correct interpretation.',
        },
      },
      required: ['studio_id', 'namespace'],
    },
  },
  {
    name: 'record_note',
    description: 'Record a free-text note in the SAG event log for the current session.',
    parameters: {
      type: 'object',
      properties: {
        text: {
          type: 'string',
          description: 'The note text to record.',
        },
        confidence: {
          type: 'number',
          description: 'Confidence level from 0.0 to 1.0 that this is the correct interpretation.',
        },
      },
      required: ['text'],
    },
  },
];

export async function callGemini(userText: string): Promise<GeminiSuggestion> {
  const ai = new GoogleGenAI({ apiKey: import.meta.env.VITE_GEMINI_API_KEY as string });

  const response = await ai.models.generateContent({
    model: 'gemini-3.5-flash',
    contents: userText,
    config: {
      tools: [{ functionDeclarations: OPERATION_FUNCTIONS }],
      thinkingConfig: { thinkingLevel: 'LOW' },
    },
  });

  const parts = response.candidates?.[0]?.content?.parts ?? [];
  const functionCalls = parts.filter((p: { functionCall?: unknown }) => p.functionCall != null);

  if (functionCalls.length === 0) {
    return {
      operation: '',
      args: {},
      confidence: 0,
      rawText: userText,
      isAmbiguous: true,
      ambiguousReason: 'no_function_call',
    };
  }

  if (functionCalls.length > 1) {
    return {
      operation: '',
      args: {},
      confidence: 0,
      rawText: userText,
      isAmbiguous: true,
      ambiguousReason: 'multiple operations suggested',
    };
  }

  const fc = functionCalls[0].functionCall as { name: string; args: Record<string, unknown> };
  const args = fc.args ?? {};
  const confidence = typeof args.confidence === 'number' ? args.confidence : 1.0;

  // Validate required fields per §14 (malformed = ambiguous)
  if (fc.name === 'load_studio' || fc.name === 'unload_studio') {
    if (typeof args.studio_id !== 'string') {
      return { operation: fc.name, args, confidence: 0, rawText: userText, isAmbiguous: true, ambiguousReason: 'malformed function args' };
    }
  }
  if (fc.name === 'register_studio') {
    if (typeof args.studio_id !== 'string' || typeof args.namespace !== 'string') {
      return { operation: fc.name, args, confidence: 0, rawText: userText, isAmbiguous: true, ambiguousReason: 'malformed function args' };
    }
  }
  if (fc.name === 'record_note') {
    if (typeof args.text !== 'string') {
      return { operation: fc.name, args, confidence: 0, rawText: userText, isAmbiguous: true, ambiguousReason: 'malformed function args' };
    }
  }

  if (confidence < 0.6) {
    return {
      operation: fc.name,
      args,
      confidence,
      rawText: userText,
      isAmbiguous: true,
      ambiguousReason: `confidence below threshold (${confidence.toFixed(2)} < 0.6)`,
    };
  }

  return {
    operation: fc.name,
    args,
    confidence,
    rawText: userText,
    isAmbiguous: false,
  };
}
