import { ensureCsrf, request } from "../api";

export type SocialPost = {
  id: number;
  caption: string;
  cta_text: string;
  cta_url: string;
  image_url: string;
  share_count: number;
  last_shared_at: string | null;
  created_at: string;
  updated_at: string;
};

export type SocialPostDraft = {
  caption: string;
  cta_text: string;
  cta_url: string;
  image_data?: string;
};

const collection = "/api/social-media/posts/";

export const loadSocialPosts = () => request<SocialPost[]>(collection);

export async function createSocialPost(draft: SocialPostDraft) {
  await ensureCsrf();
  return request<SocialPost>(collection, { method: "POST", body: JSON.stringify(draft) });
}

export async function updateSocialPost(id: number, draft: SocialPostDraft) {
  await ensureCsrf();
  return request<SocialPost>(`${collection}${id}/`, { method: "PATCH", body: JSON.stringify(draft) });
}

export async function deleteSocialPost(id: number) {
  await ensureCsrf();
  return request<void>(`${collection}${id}/`, { method: "DELETE" });
}

export async function recordSocialPostShare(id: number) {
  await ensureCsrf();
  return request<SocialPost>(`${collection}${id}/`, { method: "POST", body: "{}" });
}
