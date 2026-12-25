import GrafanaFrame from '@/components/grafana/GrafanaFrame'
function ContextSwitches() {
    return (
        <GrafanaFrame framed
            title="Context Switches"
            src="http://localhost:3000/d-solo/cpu-performance-dash/cpu-and-performance?var-interval=$__auto&orgId=1&timezone=browser&var-filter0=&var-DS_PROMETHEUS=cfuu3o0pe3ri8f&var-instance=$__all&refresh=5s&panelId=panel-401"
            height="200" width="100%"
            frameBorder="0"
        />
    );
}

export default ContextSwitches;
