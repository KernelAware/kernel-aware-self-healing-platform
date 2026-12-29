import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function CoreUtilization16Core() {
    return (
        <GrafanaFrame framed
            title="16 Core Utilization"
            src="http://localhost:3000/d-solo/cpu-performance-dash/cpu-and-performance?var-interval=$__auto&orgId=1&from=now-5m&to=now&timezone=browser&var-DS_PROMETHEUS=bfsuulzu5z4sgb&var-instance=$__all&refresh=5s&panelId=104"
            width="100%"
            height="400"
            frameBorder="0"
        />
    );
}

export default CoreUtilization16Core;