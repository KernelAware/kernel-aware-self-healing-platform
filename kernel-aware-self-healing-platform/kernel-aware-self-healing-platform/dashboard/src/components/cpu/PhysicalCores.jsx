import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function PhysicalCores() {
    return (
        <GrafanaFrame framed
            title="Physical Cores"
            src="http://localhost:3000/d-solo/cpu-performance-dash/cpu-and-performance?var-interval=$__auto&orgId=1&imezone=browser&var-filter0=&var-DS_PROMETHEUS=ffsoo1vfqiku8a&var-instance=$__all&refresh=5s&panelId=panel-202&from=now-30m&to=now&timezone=browser"
            width="100%"
            height="150"
            frameBorder="0"
        />
    );
}

export default PhysicalCores;