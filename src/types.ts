export type MentalHealthCategory = 'Positif Terindikasi (1)' | 'Netral (0)';

export interface ModelMetrics {
  name: string;
  accuracy: number;
  precision: number;
  recall: number;
  f1Score: number;
  latencyMs: number;
  ramUsageMb: number;
  throughputSamplesPerSec: number;
}

export interface ClassPerformance {
  category: string;
  indoBertBase: {
    precision: number;
    recall: number;
    f1Score: number;
  };
  indoBertweet: {
    precision: number;
    recall: number;
    f1Score: number;
  };
}

export interface ConfusionMatrixData {
  category: string;
  predictedPositif: number;
  predictedNetral: number;
}

export interface SingleModelPrediction {
  label: MentalHealthCategory;
  probabilities: {
    'Positif Terindikasi (1)': number;
    'Netral (0)': number;
  };
  latencyMs: number;
  /** RAM per model = modelFootprintMb + inferenceRamDeltaMb */
  ramUsageMb: number;
  /** Selisih RSS saat model + tokenizer dimuat (empiris) */
  modelFootprintMb?: number;
  /** Tambahan RSS selama satu kali inferensi */
  inferenceRamDeltaMb?: number;
  /** Ukuran bobot model = jumlah parameter x ukuran dtype (deterministik) */
  paramMemoryMb?: number;
  subwords: string[];
  /** Jumlah token [UNK] (OOV sejati) */
  oovCount: number;
  /** Jumlah subword lanjutan '##' (fragmentasi kata, bukan OOV) */
  subwordFragmentCount?: number;
  /** Jumlah token non-spesial */
  tokenCount?: number;
  explanation: string;
  wordWeights?: { word: string; weight: number }[];
}

export interface ComparisonPrediction {
  inputText: string;
  processedText: string;
  /** Urutan eksekusi model (diacak per request untuk menghindari bias urutan) */
  executionOrder?: ('IndoBERT-Base' | 'IndoBERTweet')[];
  firstPersonValidated: boolean;
  hasLexiconKeyword: boolean;
  indoBertBase: SingleModelPrediction;
  indoBertweet: SingleModelPrediction;
  recommendedModel: 'IndoBERTweet' | 'IndoBERT-Base';
  analysisNote: string;
}

export interface LexiconItem {
  category: MentalHealthCategory;
  keywords: string[];
  description: string;
}

export interface TweetSample {
  id: string;
  text: string;
  groundTruth: MentalHealthCategory;
  description: string;
  hasCodeMixing: boolean;
  hasSlang: boolean;
}

export interface PreprocessingStep {
  step: number;
  title: string;
  description: string;
  bypassReason?: string;
  exampleInput: string;
  exampleOutput: string;
}
