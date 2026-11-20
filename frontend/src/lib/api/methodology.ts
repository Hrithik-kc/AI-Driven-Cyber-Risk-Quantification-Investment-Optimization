import { apiClient } from "./client";

export interface MethodologySectionMeta {
  section_key: string;
  title: string;
  description: string;
}

export interface MethodologyCatalogResponse {
  sections: MethodologySectionMeta[];
  disclaimer: string;
}

export interface MethodologyDetailResponse {
  section_key?: string;
  section?: string;
  title: string;
  description?: string;
  content?: string;
  content_markdown?: string;
  disclaimer?: string;
}

export async function listMethodologySections(): Promise<MethodologyCatalogResponse> {
  return apiClient<MethodologyCatalogResponse>("api/methodology", { method: "GET" });
}

export async function getMethodologySection(section: string): Promise<MethodologyDetailResponse> {
  return apiClient<MethodologyDetailResponse>(`api/methodology/${encodeURIComponent(section)}`, {
    method: "GET",
  });
}
