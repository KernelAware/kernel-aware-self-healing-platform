import GrafanaFrame from '@/components/grafana/GrafanaFrame'

function AllLogs() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-83&from=now-12h&to=now"
          width="100%" height="600" frameBorder="0" />
  );
}


export{ AllLogs };