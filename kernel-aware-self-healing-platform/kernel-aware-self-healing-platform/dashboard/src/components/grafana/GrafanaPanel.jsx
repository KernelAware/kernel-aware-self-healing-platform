import GrafanaFrame from '@/components/grafana/GrafanaFrame'
export default function GrafanaPanel({
  url,
  height = "320px",
}) {
  return (
    <div className="w-full rounded-xl overflow-hidden border border-border">
      <GrafanaFrame
        src={url}
        title="Grafana Panel"
        width="100%"
        height={height}
        frameBorder="0"
      />
    </div>
  );
}