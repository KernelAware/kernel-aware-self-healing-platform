import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function ProcessesTable() {
  return (
    <GrafanaFrame framed
      title="Processes Table"
      src="http://localhost:3000/d-solo/ad4g4h6/new-dashboarddash?orgId=1&tfrom=now-5m&to=now&refresh=30m&timezone=browser&panelId=panel-1"
      width="100%"
      height="340"
      frameBorder="0"
    />
  );
}

export default ProcessesTable;