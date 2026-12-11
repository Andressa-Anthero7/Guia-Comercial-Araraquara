import { ensureCsrf, request } from "../api";

export type SocialMediaSettings = {
  facebookEnabled: boolean;
  instagramEnabled: boolean;
  instagramUrl: string;
  /** null means keep the server image; empty string means remove it. */
  coverImageDataUrl: string | null;
  coverImageUrl: string;
  shareText: string;
};

type ApiSocialMediaSettings = {
  facebook_enabled: boolean;
  instagram_enabled: boolean;
  instagram_url: string;
  cover_image_url: string;
  share_text: string;
};

export const SOCIAL_MEDIA_EVENT = "gca:social-media-settings-change";

export const DEFAULT_SOCIAL_MEDIA_SETTINGS: SocialMediaSettings = {
  facebookEnabled: true,
  instagramEnabled: true,
  instagramUrl: "https://www.instagram.com/guiacomararaquara/",
  coverImageDataUrl: null,
  coverImageUrl: "",
  shareText: "Encontre comércios, empresas e serviços em Araraquara no Guia Comercial Araraquara.",
};

let currentSettings = DEFAULT_SOCIAL_MEDIA_SETTINGS;
const fromApi = (value: ApiSocialMediaSettings): SocialMediaSettings => ({
  facebookEnabled: value.facebook_enabled,
  instagramEnabled: value.instagram_enabled,
  instagramUrl: value.instagram_url,
  coverImageDataUrl: null,
  coverImageUrl: value.cover_image_url,
  shareText: value.share_text,
});

export function getSocialMediaSettings(): SocialMediaSettings {
  return currentSettings;
}

export async function loadSocialMediaSettings(): Promise<SocialMediaSettings> {
  try {
    currentSettings = fromApi(await request<ApiSocialMediaSettings>("/api/social-media/settings/"));
  } catch {
    // Keep public social links available if the settings service is unavailable.
  }
  window.dispatchEvent(new CustomEvent(SOCIAL_MEDIA_EVENT, { detail: currentSettings }));
  return currentSettings;
}

export async function saveSocialMediaSettings(settings: SocialMediaSettings): Promise<SocialMediaSettings> {
  await ensureCsrf();
  const saved = await request<ApiSocialMediaSettings>("/api/social-media/settings/", {
    method: "PUT",
    body: JSON.stringify({
      facebook_enabled: settings.facebookEnabled,
      instagram_enabled: settings.instagramEnabled,
      instagram_url: settings.instagramUrl,
      share_text: settings.shareText,
      ...(settings.coverImageDataUrl !== null ? { cover_image: settings.coverImageDataUrl } : {}),
    }),
  });
  currentSettings = fromApi(saved);
  window.dispatchEvent(new CustomEvent(SOCIAL_MEDIA_EVENT, { detail: currentSettings }));
  return currentSettings;
}
