"use client"

import {
  dotColorForWorkflow,
  dotColorForSelfHeal,
  failingWorkflows,
  isBotWorkflow,
  collectionPauseSummary,
  collectionRecoveryMessage,
  recordedBotLaneStarts,
  botActivityPresentation,
  postingStatePresentation,
} from "../../lib/automation-status.js"

function AutomationDot({ name, color, tooltip }) {
  const colorClass = {
    green: "automation-dot-green",
    yellow: "automation-dot-yellow",
    gray: "automation-dot-gray",
    red: "automation-dot-red",
  }[color] || "automation-dot-gray"
  return (
    <span className={`automation-dot ${colorClass}`} title={tooltip}>
      <span className="automation-dot-label">{name}</span>
    </span>
  )
}

function dotColorForRoutine(routine) {
  if (!routine?.last_run_at) return "gray"
  // Routine fires daily; mark gray if last beacon older than 25h.
  const ageMs = Date.now() - new Date(routine.last_run_at).getTime()
  if (Number.isNaN(ageMs)) return "gray"
  if (ageMs > 25 * 60 * 60 * 1000) return "gray"
  if (routine.last_run_outcome === "error") return "yellow"
  return "green"
}

export function AutomationStatusStrip({ status, error, runHistory, localPreview = false }) {
  if (localPreview === true) {
    return (
      <div className="automation-strip">
        <span className="automation-title">Local preview</span>
        <span>Live collection and publishing are off in this test dashboard.</span>
      </div>
    )
  }
  if (error) {
    return (
      <div className="automation-strip automation-strip-error">
        <span className="automation-title">Automation</span>
        <span className="automation-error">unavailable: {error}</span>
      </div>
    )
  }
  if (!status) {
    return (
      <div className="automation-strip">
        <span className="automation-title">Automation</span>
        <span className="automation-loading">loading…</span>
      </div>
    )
  }
  const workflows = status.workflows || []
  const routine = status.routine || {}
  const selfHeal = status.self_heal || {}
  const pm = postingStatePresentation(status.posting_state_summary)
  const failing = failingWorkflows(status)
  const pause = collectionPauseSummary(status)
  const botWorkflow = workflows.find(isBotWorkflow)
  const saved = status.saved_bot_lanes
  const displayed = recordedBotLaneStarts(runHistory)
  // Fall back only when the separate Automation read failed. A successful
  // strict read with a null lane may have seen conflicting history.
  const latest = (lane) => !saved || Date.parse(displayed[lane]) > Date.parse(saved[lane])
    ? displayed[lane] : saved[lane]
  const alerts = latest("alerts")
  const sender = latest("dueSender")
  const overdue = collectionRecoveryMessage(status.collection_recovery, alerts)
  const activity = botActivityPresentation(botWorkflow?.current_activity)

  return (
    <>
      {failing.length > 0 && (
        <div className="automation-banner" role="alert">
          <span className="automation-banner-icon" aria-hidden="true">⚠</span>
          <span className="automation-banner-text">
            {failing.length} workflow check{failing.length > 1 ? "s" : ""} need{failing.length === 1 ? "s" : ""} attention:{" "}
            <strong>{failing.map((wf) => wf.name).join(", ")}</strong>
            {" "}— inspect run results and access errors; recovery is unverified.
          </span>
        </div>
      )}
      <div className="automation-strip">
        <span className="automation-title">Automation</span>
        {workflows.map((wf) => (
          <AutomationDot
            key={wf.file}
            name={wf.name}
            color={dotColorForWorkflow(wf, status.collection_pause)}
            tooltip={`${wf.name} — state: ${wf.state}, last run: ${
              wf.last_run_at ? new Date(wf.last_run_at).toUTCString() : "never"
            }, conclusion: ${wf.last_run_conclusion || "none"}${
              wf.error ? `, ERROR: ${wf.error}` : ""
            }`}
          />
        ))}
        <AutomationDot
          name="routine"
          color={dotColorForRoutine(routine)}
          tooltip={`${routine.name || "routine"} — last run: ${
            routine.last_run_at ? new Date(routine.last_run_at).toUTCString() : "never"
          }, outcome: ${routine.last_run_outcome || "unknown"}`}
        />
        <AutomationDot
          name="self-heal"
          color={dotColorForSelfHeal({
            run_at: selfHeal.last_run_at,
            outcome: selfHeal.last_run_outcome,
          })}
          tooltip={`workflow self-heal routine — last run: ${
            selfHeal.last_run_at ? new Date(selfHeal.last_run_at).toUTCString() : "never"
          }, outcome: ${selfHeal.last_run_outcome || "unknown"}${
            selfHeal.failing != null ? `, failing: ${selfHeal.failing}` : ""
          }`}
        />
        <span className="automation-spacer" />
      {pm.status === "recorded" ? (
        <span className="automation-posting-mode" title={`Saved pending decisions checked ${new Date(pm.checked_at).toUTCString()}. Final source and publication checks still apply.`}>
          {pm.attention_required_count} need{pm.attention_required_count === 1 ? "s" : ""} attention /{" "}
          {pm.auto_scheduled_count} auto-approved / {pm.manual_approved_count} manually approved /{" "}
          {pm.unresolved_send_count} unresolved send{pm.unresolved_send_count === 1 ? "" : "s"}
        </span>
      ) : (
        <span className="automation-posting-mode automation-posting-mode-error">
          Saved approvals unavailable
        </span>
      )}
      </div>
      <div className="automation-pause-status">
        <p>{pause.collection}</p>
        <p>{pause.dashboard}{pause.mismatch ? " Collection and dashboard settings differ." : ""}</p>
        {botWorkflow && (
          <p className="automation-retained-run">
            Last recorded bot workflow: {botWorkflow.last_run_conclusion || "no decisive result"}
            {botWorkflow.last_run_at ? ` · ${new Date(botWorkflow.last_run_at).toUTCString()}` : " · no run time"}.
            {botWorkflow.error ? ` Check error: ${botWorkflow.error}` : ""}
          </p>
        )}
        {botWorkflow && (
          <div className="automation-retained-run">
            <p>{activity.message}</p>
            {activity.runs.map((run) => (
              <p key={run.id}>
                <a className="automation-activity-link" href={run.href} target="_blank" rel="noopener noreferrer"
                  aria-label={`Open bot workflow run ${run.id} in GitHub (new tab)`}>
                  Run {run.id}
                </a>{" "}· {run.label} · {new Date(run.created_at).toUTCString()}
              </p>
            ))}
            {activity.checked_at && (
              <p>Activity checked {new Date(activity.checked_at).toUTCString()}.</p>
            )}
          </div>
        )}
        {overdue && <p className="automation-collection-overdue" role="status"><strong>{overdue}</strong></p>}
        <p className="automation-retained-run">
          {alerts ? `Last saved alerts run started ${new Date(alerts).toUTCString()}.` : "Saved alerts run timing unavailable."}
        </p>
        <p className="automation-retained-run">
          {sender ? `Last saved due-sender run started ${new Date(sender).toUTCString()}.` : "Saved due-sender timing unavailable."}
        </p>
      </div>
    </>
  )
}
