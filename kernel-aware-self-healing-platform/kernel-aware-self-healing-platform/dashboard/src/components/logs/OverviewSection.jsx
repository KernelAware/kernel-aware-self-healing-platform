import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function KernelLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-4&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}


function JournalLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-5&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}


function AuthLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-6&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function SecurityEvents() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-7&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function FailedLogins() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-8&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function FailedServices() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-9&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function LoggedInUsers() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-10&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function ApplicationLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-11&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}
function CronLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-12&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}
function ExistingLogFiles() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-13&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}
function MissingLogFiles() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-14&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}
function TotalLogSize() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-15&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}
function LargeLogFiles() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-16&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}
function ServiceRestarts() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-17&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}




export { KernelLogs, JournalLogs, AuthLogs ,SecurityEvents ,FailedLogins ,FailedServices,LoggedInUsers , ApplicationLogs ,CronLogs, ExistingLogFiles ,MissingLogFiles ,TotalLogSize ,LargeLogFiles, ServiceRestarts };