import { streamChat as raw } from "../../legacy/api.js";

export type StreamResult = { ok: boolean; error?: string; retryable?: boolean; stale?: boolean; threadId?: number | null; reply?: string; status?: string; replayed?: boolean; reply_source?: string; timeout?: boolean; figures_used?: ChatFigure[] };
export type ChatFigure = { label: string; value: string; unit?: string; source?: string; status?: string; as_of?: string };
type StreamArgs = { message: string; threadId: number | null; clientMessageId: string; onChunk: (t: string) => void; signal?: AbortSignal; expectedSnapshotId?: string | null };

/** POST /chat/stream (server-sent events), typed. The behaviour lives in the shared api module. */
export const streamChat = raw as unknown as (a: StreamArgs) => Promise<StreamResult>;
