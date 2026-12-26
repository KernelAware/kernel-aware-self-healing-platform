import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function OOMEvents() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-19&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}


function FileSystemErrors() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-20&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
    );
}


function HardwareErrors() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-21&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
    );
}

function NetworkErrors() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-22&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
  );
}

function BootLogs() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-23&from=now-12h&to=now"
          width="100%" height="100" frameBorder="0" />
    );
}

function KernelJournalLogs() {
    return (
        <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-24&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function KernelLogs2() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-25&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function OOMKillerLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-26&from=now-5y&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function FilesystemErrorLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-27&from=now-5y&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function HardwareErrorLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-28&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function NetworkErrorLogs() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-29&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}
function BootLogs2() {
  return (
      <GrafanaFrame framed
          src="http://localhost:3000/d-solo/ad9kz2v/logs-viewer?orgId=1&timezone=browser&refresh=10s&panelId=panel-30&from=now-12h&to=now"
          width="100%" height="400" frameBorder="0" />
  );
}





export { OOMEvents,FileSystemErrors,HardwareErrors , NetworkErrors ,BootLogs, KernelJournalLogs ,KernelLogs2 ,OOMKillerLogs ,FilesystemErrorLogs, HardwareErrorLogs ,NetworkErrorLogs,BootLogs2};