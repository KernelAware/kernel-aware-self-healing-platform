import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function SSHEvents() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-32&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}


function SudoEvents() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-33&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
    );
}


function PermissionDenied() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-34&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
    );
}

function PrivilegeEscalation() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-35&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function AuthFailures() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-36&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
    );
}

function SuccessfulLogins() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-37&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}
function AuthenticationLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-38&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function FailedLogins2() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-39&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function SuccessfulLogins2() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-40&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function SSHLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-41&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function SudoLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-42&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function PermissionDeniedLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-43&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function PrivilegeEscalationLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-44&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function AuthenticationFailures() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-45&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function SecurityEvents2() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-46&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function RootLoginEvents() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-47&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}





export { SSHEvents,SudoEvents,PermissionDenied,PrivilegeEscalation,AuthFailures,SuccessfulLogins ,AuthenticationLogs,FailedLogins2,SuccessfulLogins2,SSHLogs,SudoLogs,PermissionDeniedLogs, PrivilegeEscalationLogs,AuthenticationFailures,SecurityEvents2,RootLoginEvents};