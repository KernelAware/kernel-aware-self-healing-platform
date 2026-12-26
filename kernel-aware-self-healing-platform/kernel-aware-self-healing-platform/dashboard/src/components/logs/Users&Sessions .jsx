import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function ActiveUsers() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-62&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function LoginHistory() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-63&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function RootLogins() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-64&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function RemoteLogins() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-65&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function LocalLogins() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-66&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function LoggedInUsers2() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-67&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function LoginHistory2() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-68&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function RootLoginEvents2() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-69&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

function RemoteLoginEvents() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-70&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}


function CronLogs2() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-71&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function ApplicationLogs2() {
  return (
    <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-72&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}

export {  ActiveUsers, LoginHistory, RootLogins, RemoteLogins, LocalLogins, LoggedInUsers2, LoginHistory2, RootLoginEvents2, RemoteLoginEvents, CronLogs2, ApplicationLogs2

};