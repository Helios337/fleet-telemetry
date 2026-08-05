interface Alert {
  id: number;
  time: string;
  vehicle_id: string;
  alert_type: string;
  severity: string;
  value?: number;
  threshold?: number;
  message?: string;
}

const severityColors: Record<string, string> = {
  critical: '#ef4444',
  warning: '#eab308',
  info: '#3b82f6',
};

const severityBg: Record<string, string> = {
  critical: 'rgba(239,68,68,0.1)',
  warning: 'rgba(234,179,8,0.1)',
  info: 'rgba(59,130,246,0.1)',
};

export default function AlertsPanel({ alerts }: { alerts: Alert[] }) {
  return (
    <div className="bg-fleet-card border border-fleet-border rounded-lg h-full max-h-[calc(100vh-200px)] flex flex-col">
      <div className="p-3 border-b border-fleet-border">
        <h2 className="text-sm font-semibold text-fleet-text">Alerts</h2>
        <span className="text-xs text-fleet-muted">{alerts.length} recent</span>
      </div>

      <div className="flex-1 overflow-y-auto">
        {alerts.length === 0 && (
          <div className="p-4 text-center text-fleet-muted text-sm">No alerts</div>
        )}
        {alerts.map((alert) => (
          <div
            key={alert.id || `${alert.time}-${alert.vehicle_id}-${alert.alert_type}`}
            className="p-3 border-b border-fleet-border/50 hover:bg-white/5 transition-colors"
            style={{ backgroundColor: severityBg[alert.severity] || 'transparent' }}
          >
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-mono text-fleet-text">{alert.vehicle_id}</span>
              {alert.severity && (
                <span
                  className="text-[10px] uppercase px-1.5 py-0.5 rounded"
                  style={{
                    backgroundColor: severityColors[alert.severity] + '33',
                    color: severityColors[alert.severity],
                  }}
                >
                  {alert.severity}
                </span>
              )}
            </div>
            <div className="text-xs text-fleet-muted mb-1">{alert.message}</div>
            <div className="text-[10px] text-fleet-muted">
              {alert.time ? new Date(alert.time).toLocaleTimeString() : ''}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}