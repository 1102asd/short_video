import { ArrowLeft, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";

interface EmptyProjectProps {
  busy: boolean;
  canCancel: boolean;
  onCreate: (settings: {
    title: string;
    premise: string;
    genre: string;
    tone: string;
    target_duration: number;
  }) => Promise<void>;
  onCancel: () => void;
}

export function EmptyProject({
  busy,
  canCancel,
  onCreate,
  onCancel
}: EmptyProjectProps) {
  const [title, setTitle] = useState("");
  const [premise, setPremise] = useState("");
  const [genre, setGenre] = useState("悬疑");
  const [tone, setTone] = useState("克制、有画面感");
  const [duration, setDuration] = useState(90);

  async function submit(event: FormEvent) {
    event.preventDefault();
    await onCreate({
      title: title.trim(),
      premise: premise.trim(),
      genre,
      tone: tone.trim(),
      target_duration: duration
    });
  }

  return (
    <main className="empty-project" id="main-workspace">
      <div className="empty-copy">
        <div className="empty-brand">
          <Sparkles size={18} />
          <span>幕间</span>
        </div>
        <h1>把一个故事方向，变成一条可以发布的竖屏视频。</h1>
        <p>故事、分镜、画面、旁白和字幕都会留在同一个项目里，随时回来改。</p>
      </div>

      <form className="new-project-form" onSubmit={submit}>
        <div className="field-group">
          <label htmlFor="new-title">故事标题</label>
          <input
            id="new-title"
            name="title"
            autoComplete="off"
            value={title}
            required
            maxLength={160}
            placeholder="例如：最后一班渡船"
            onChange={(event) => setTitle(event.target.value)}
          />
        </div>
        <div className="field-group">
          <label htmlFor="new-premise">一句话故事</label>
          <textarea
            id="new-premise"
            name="premise"
            autoComplete="off"
            rows={5}
            required
            value={premise}
            placeholder="写下一个转折、一个秘密，或一个必须被讲完的人。"
            onChange={(event) => setPremise(event.target.value)}
          />
        </div>
        <div className="field-row">
          <div className="field-group">
            <label htmlFor="new-genre">类型</label>
            <select
              id="new-genre"
              name="genre"
              value={genre}
              onChange={(event) => setGenre(event.target.value)}
            >
              {["悬疑", "民间故事", "历史", "情感", "奇幻", "都市"].map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>
          <div className="field-group">
            <label htmlFor="new-tone">语气</label>
            <input
              id="new-tone"
              name="tone"
              autoComplete="off"
              value={tone}
              onChange={(event) => setTone(event.target.value)}
            />
          </div>
        </div>
        <div className="field-group">
          <div className="field-label-line">
            <label htmlFor="new-duration">目标时长</label>
            <strong>{duration} 秒</strong>
          </div>
          <input
            id="new-duration"
            name="target_duration"
            type="range"
            min={30}
            max={300}
            step={15}
            value={duration}
            onChange={(event) => setDuration(Number(event.target.value))}
          />
        </div>
        <div className="form-actions">
          {canCancel ? (
            <button className="button button-quiet" type="button" onClick={onCancel}>
              <ArrowLeft size={15} />
              返回当前项目
            </button>
          ) : null}
          <button
            className="button button-primary"
            type="submit"
            disabled={busy || !title.trim() || !premise.trim()}
          >
            <Sparkles size={15} />
            创建并开始
          </button>
        </div>
      </form>
    </main>
  );
}
