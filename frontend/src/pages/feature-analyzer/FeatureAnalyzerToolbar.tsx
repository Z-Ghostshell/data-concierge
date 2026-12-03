interface FeatureAnalyzerToolbarProps {
  keyPrefix: string;
  onKeyPrefixChange: (value: string) => void;
  sampleSize: number;
  onSampleSizeChange: (value: number) => void;
  maxRecords?: number;
}

export default function FeatureAnalyzerToolbar({
  keyPrefix,
  onKeyPrefixChange,
  sampleSize,
  onSampleSizeChange,
  maxRecords = 500,
}: FeatureAnalyzerToolbarProps) {
  return (
    <div className="flex flex-wrap gap-2 mb-4 items-center">
      <input
        type="text"
        placeholder="Key prefix filter"
        value={keyPrefix}
        onChange={(e) => onKeyPrefixChange(e.target.value)}
        className="border border-slate-200 rounded-lg px-3 py-2 text-sm w-48"
      />
      <label className="flex items-center gap-1.5 text-sm text-slate-600">
        Records
        <input
          type="number"
          min={10}
          max={maxRecords}
          value={sampleSize}
          onChange={(e) => onSampleSizeChange(Number(e.target.value))}
          className="border border-slate-200 rounded-lg px-2 py-1.5 text-sm w-20"
          title={`Number of signal rows to sample (10–${maxRecords})`}
        />
      </label>
    </div>
  );
}
