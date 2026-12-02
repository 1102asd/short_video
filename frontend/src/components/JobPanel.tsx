import {
  AlertCircle,
  CheckCircle2,
  Clapperboard,
  Image as ImageIcon,
  Loader2,
  Mic2,
  Sparkles
} from "lucide-react";

import type { Job, Project } from "../types";
import { nextAction, statusLabel } from "../utils";

interface JobPanelProps {
  project: Project;
  job: Job | null;
  busy: boolean;
  onGenerateStory: () => void;
  onGenerateImages: () => void;
  onGenerateSpeech: () => void;
  onRender: () => void;
}

export function JobPanel({
  project,
  job,
  busy,
  onGenerateStory,
  onGenerateImages,
  onGenerateSpeech,
  onRender
}: JobPanelProps) {
  const allImagesReady =
    project.scenes.length > 0 && project.scenes.every((scene) => scene.image_url);
  const running = job?.status === "queued" || job?.status === "running";

  const action = !project.scenes.length
    ? {
        label: "生成故事",
        icon: Sparkles,
        run: onGenerateStory
      }
    : !allImagesReady
      ? {
          label: "生成全部画面",
          icon: ImageIcon,
          run: onGenerateImages
        }
      : !project.subtitle_url
        ? {
            label: "生成旁白字幕",
            icon: Mic2,
            run: onGenerateSpeech
          }
        : {
            label: project.export_url ? "重新合成" : "合成为成片",
            icon: Clapperboard,
            run: onRender
          };
  const ActionIcon = action.icon;

  return (
    <section className="job-panel" aria-label="生成任务">
      <div className="job-heading">
        <div>
          <span>下一步</span>
          <strong>{nextAction(project.status)}</strong>
        </div>
        <span className="status-copy">{statusLabel(project.status)}</span>
      </div>

      {job ? (
        <div className={`job-card job-${job.status}`}>
          <div className="job-card-top">
            {job.status === "failed" || job.status === "cancelled" ? (
              <AlertCircle size={17} />
            ) : job.status === "succeeded" ? (
              <CheckCircle2 size={17} />
            ) : (
              <Loader2 className="spin" size={17} />
            )}
            <span>{job.message}</span>
            <strong>{job.progress}%</strong>
          </div>
          <div className="progress-track" aria-label={`任务进度 ${job.progress}%`}>
            <span style={{ width: `${job.progress}%` }} />
          </div>
          {job.error_message ? <p className="job-error">{job.error_message}</p> : null}
        </div>
      ) : null}

      <button
        className="button button-primary job-action"
        type="button"
        disabled={busy || running}
        onClick={action.run}
      >
        <ActionIcon size={16} />
        {action.label}
      </button>
    </section>
  );
}
