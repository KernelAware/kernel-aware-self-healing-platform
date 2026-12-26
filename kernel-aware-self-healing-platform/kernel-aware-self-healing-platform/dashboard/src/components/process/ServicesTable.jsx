import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function ProcessesTable() {
  return (
    <GrafanaFrame framed
      title="CPU Panel"
      src="http://localhost:3000/d-solo/ad4g4h6/new-dashboarddash?orgId=1&from=1784566387244&to=1784566687244&timezone=browser&tab=transformations&refresh=30m&panelId=panel-2"
      width="100%"
      height="340"
      frameBorder="0"
    />
  );
}

export default ProcessesTable;
