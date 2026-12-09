import { Button } from "@/components/ui/Button";
import { Card, SectionLabel } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { ProvenanceBadge } from "@/components/ui/ProvenanceBadge";
import { ModelInputsPanel } from "./ModelInputsPanel";
import { GoalTargetPanel } from "./GoalTargetPanel";
import { ChatComposer } from "./ChatComposer";
import {
  ACTION_STEP,
  ANSWER,
  ASSISTANT_HEADER,
  ASSUMPTIONS,
  RATIONALE,
  SUGGESTED_PROMPTS,
  USER_QUESTION,
  VERIFICATION_NOTE,
} from "@/lib/data/assistant";

function UserBubble() {
  return (
    <div className="flex flex-col items-end gap-2">
      <span className="font-body text-body-sm text-on-surface-variant">
        You · 10:42 AM
      </span>
      <p className="max-w-[85%] rounded-xl rounded-br-md bg-primary px-5 py-4 font-body text-body-md text-on-primary">
        {USER_QUESTION}
      </p>
    </div>
  );
}

function AssistantAnswer() {
  return (
    <Card className="flex flex-col gap-6 !p-0">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-t-[24px] bg-primary-fixed px-6 py-4 md:px-8">
        <span className="inline-flex items-center gap-2 font-body text-body-sm font-medium text-on-primary-container">
          <Icon name="auto_awesome" className="text-[16px]" />
          Generated guidance · verification needed
        </span>
        <span className="font-body text-body-sm text-on-surface-variant">
          {VERIFICATION_NOTE}
        </span>
      </div>

      <div className="flex flex-col gap-6 px-5 pb-6 md:px-7">
        <div className="flex flex-col gap-3">
          <h2 className="font-headline text-headline-sm text-on-surface">
            {ANSWER.headline}
          </h2>
          <p className="max-w-2xl font-body text-body-md text-on-surface-variant">
            {ANSWER.body}
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          {ANSWER.stats.map((stat) => (
            <div
              key={stat.label}
              className="flex flex-col gap-1 rounded-xl bg-surface-section p-4"
            >
              <span className="font-body text-body-sm text-on-surface-variant">
                {stat.label}
              </span>
              <span className="font-metric-md text-metric-md tabular-nums text-on-surface">
                {stat.value}
              </span>
              <span className="font-body text-body-sm text-on-surface-variant">
                {stat.sub}
              </span>
            </div>
          ))}
        </div>

        <div className="flex flex-col gap-4 rounded-lg border border-outline p-4 md:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="inline-flex items-center gap-2 font-title text-title-md text-on-surface">
              <Icon name="schema" className="text-[18px]" />
              Assumptions &amp; data sources
            </span>
            <ProvenanceBadge
              provenance="ai"
              label={ASSISTANT_HEADER.provenanceNote}
            />
          </div>
          <div className="grid grid-cols-2 gap-5 sm:grid-cols-4">
            {ASSUMPTIONS.map((a) => (
              <div key={a.label} className="flex flex-col gap-1.5">
                <span className="font-body text-body-sm text-on-surface-variant">
                  {a.label}
                </span>
                <span className="font-title text-title-md tabular-nums text-on-surface">
                  {a.value}
                </span>
                <ProvenanceBadge provenance={a.provenance} />
              </div>
            ))}
          </div>
          <div className="flex items-start gap-3 rounded-xl bg-provenance-warning-bg p-4 font-body text-body-sm text-provenance-warning-text">
            <Icon name="warning" className="mt-0.5 text-[18px]" />
            <span>{ANSWER.caveat}</span>
          </div>
        </div>

        <div className="flex flex-col gap-4">
          <SectionLabel>Rationale &amp; recommended next steps</SectionLabel>
          {RATIONALE.map((step) => (
            <div key={step.title} className="flex items-start gap-3">
              <Icon
                name="check_circle"
                className="mt-0.5 text-[18px] text-primary"
              />
              <p className="font-body text-body-sm text-on-surface-variant">
                <strong className="text-on-surface">{step.title}:</strong>{" "}
                {step.body}
              </p>
            </div>
          ))}
          <div className="flex items-start gap-3">
            <Icon
              name="arrow_forward"
              className="mt-0.5 text-[18px] text-primary"
            />
            <p className="font-body text-body-sm text-on-surface-variant">
              <strong className="text-on-surface">Actionable step:</strong>{" "}
              {ACTION_STEP}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 border-t border-outline pt-5">
          <Button icon="play_arrow">Apply to simulation</Button>
          <Button variant="secondary" icon="science">
            Challenge assumption
          </Button>
        </div>
      </div>
    </Card>
  );
}

export function AssistantView() {
  return (
    <div className="flex flex-col gap-8 lg:gap-10">
      <header className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="max-w-3xl font-display text-display-lg-mobile text-on-surface sm:text-display-lg">
            Plan &amp; Assistant
          </h1>
          <ProvenanceBadge provenance="ai" label="AI · Not validated" />
        </div>
        <p className="max-w-2xl font-body text-body-lg text-on-surface-variant">
          Ask about trade-offs, goal pacing, and assumptions. Responses are
          generated guidance and are not certified financial advice.
        </p>
        <div className="flex flex-wrap items-center gap-3 font-body text-body-sm text-on-surface-variant">
          <span className="inline-flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-primary" />
            {ASSISTANT_HEADER.scenario}
          </span>
          <span className="hidden h-4 w-px bg-outline sm:block" />
          <span>{ASSISTANT_HEADER.disclaimer} (OP-008)</span>
        </div>
      </header>

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap gap-2">
          {SUGGESTED_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              className="rounded-full border border-outline bg-surface px-4 py-2 font-body text-body-sm text-on-surface-variant transition-colors hover:border-tertiary-accent hover:text-primary"
            >
              {prompt}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" icon="add">
            New
          </Button>
          <Button variant="ghost" size="sm" icon="ios_share">
            Export
          </Button>
          <Button variant="ghost" size="sm" icon="delete">
            Clear
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-8 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="flex flex-col gap-8">
          <div className="flex flex-col gap-6">
            <UserBubble />
            <AssistantAnswer />
          </div>

          <div className="flex items-center gap-3 rounded-full bg-surface-section px-5 py-3">
            <Icon name="autorenew" className="animate-spin text-primary" />
            <span className="font-body text-body-sm text-on-surface-variant">
              Agent synthesizing financial impact with conservative safety
              margins…
            </span>
          </div>

          <ChatComposer />
        </div>

        <div className="flex flex-col gap-5 xl:sticky xl:top-20 xl:self-start">
          <ModelInputsPanel />
          <GoalTargetPanel />
        </div>
      </div>
    </div>
  );
}
