import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function ProcessesStatus() {
  return (
    <GrafanaFrame
      title="CPU Panel"
      src="http://localhost:3000/d-solo/ad4g4h6/new-dashboarddash?orgId=1&from=1784573716123&to=1784574016123&timezone=browser&tab=transformations&refresh=1m&showCategory=Standard%20options&dtab=New-tab&panelId=panel-5"
      width="100%"
      height="100%"
      frameBorder="0"
    />
  );
}

export default ProcessesStatus;