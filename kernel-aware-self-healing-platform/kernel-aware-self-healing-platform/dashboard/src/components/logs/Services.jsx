import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function RunningServices() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-49&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function FailedServices2() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-50&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function RestartEvents() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-51&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function StatusChanges() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-52&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function ServiceLogs() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-53&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function StartedServices() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-54&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function StoppedServices() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-55&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function ReloadedServices() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-56&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function FailedServicesLogs() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-57&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function RestartEventsLogs() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-58&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function RunningServicesLogs() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-59&from=now-15m&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function ServiceStatusChanges() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-60&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

export {  RunningServices,  FailedServices2,  RestartEvents, StatusChanges, ServiceLogs,  StartedServices,  StoppedServices,  ReloadedServices,  FailedServicesLogs,  RestartEventsLogs,  RunningServicesLogs,  ServiceStatusChanges
};