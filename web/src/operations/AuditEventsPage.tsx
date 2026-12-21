import { useEffect, useState } from "react";

import { adminRequest } from "../api/client";
import { records, textField, numberField } from "./operationTypes";

function micros(item: Record<string, unknown>, key: string): string {
  const value = numberField(item, key);
  return value === null ? "미확인" : `$${(value / 1_000_000).toFixed(6)}`;
}

function usage(item: Record<string, unknown>): string {
  if (!item.usage || typeof item.usage !== "object") return "미확인";
  const values = Object.entries(item.usage).filter(([, value]) => typeof value === "number");
  return values.length ? values.map(([key, value]) => `${key} ${String(value)}`).join(" · ") : "미확인";
}

export function AuditEventsPage() {
  const [audit, setAudit] = useState<Array<Record<string, unknown>> | null>(null);
  const [events, setEvents] = useState<Array<Record<string, unknown>> | null>(null);
  const [accounting, setAccounting] = useState<Array<Record<string, unknown>> | null>(null);
  const [accountingFailed, setAccountingFailed] = useState(false);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    void Promise.all([adminRequest<unknown>("/audit"), adminRequest<unknown>("/events")]).then(
      ([auditValue, eventValue]) => {
        if (!active) return;
        setAudit(records(auditValue));
        setEvents(records(eventValue));
      },
      () => { if (active) setFailed(true); },
    );
    void adminRequest<unknown>("/accounting/events").then(
      value => { if (active) setAccounting(records(value)); },
      () => { if (active) setAccountingFailed(true); },
    );
    return () => { active = false; };
  }, []);
  if (failed) return <p role="alert">Audit와 event를 불러올 수 없습니다.</p>;
  if (audit === null || events === null) return <p role="status">Audit와 event를 불러오고 있습니다.</p>;
  return (
    <section aria-labelledby="audit-title"><h1 id="audit-title">감사 및 이벤트</h1>
      <h2>감사 기록</h2><table><thead><tr><th>Action</th><th>Target</th><th>시각</th></tr></thead><tbody>{audit.map((item, index) => <tr key={`${textField(item, "action")}-${String(index)}`}><td>{textField(item, "action")}</td><td>{textField(item, "target_type")}</td><td>{textField(item, "created_at")}</td></tr>)}</tbody></table>
      <h2>운영 이벤트</h2><table><thead><tr><th>Event</th><th>Severity</th><th>시각</th></tr></thead><tbody>{events.map((item, index) => <tr key={`${textField(item, "event_type")}-${String(index)}`}><td>{textField(item, "event_type")}</td><td>{textField(item, "severity")}</td><td>{textField(item, "created_at")}</td></tr>)}</tbody></table>
      <h2>변환 사용량·비용</h2>
      {accountingFailed ? <p role="alert">변환 정산 기록을 불러올 수 없습니다.</p> : accounting === null ? <p role="status">변환 정산 기록을 불러오고 있습니다.</p> : <table><thead><tr><th>Tenant</th><th>단계·모델</th><th>사용량</th><th>단가 버전</th><th>예약</th><th>계산액</th><th>실청구</th><th>보류</th><th>정산 상태</th></tr></thead><tbody>{accounting.map(item => <tr key={textField(item, "attempt_id")}><td>{textField(item, "tenant_id")}</td><td>{textField(item, "stage")} · {textField(item, "model_id")}</td><td>{usage(item)}</td><td>{textField(item, "price_version")}</td><td>{micros(item, "reserved_micros")}</td><td>{micros(item, "calculated_micros")}</td><td>{micros(item, "provider_billed_micros")}</td><td>{micros(item, "retained_micros")}</td><td>{textField(item, "accounting_state")}</td></tr>)}</tbody></table>}
    </section>
  );
}

