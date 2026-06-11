export interface StudioInfo {
  studio_id: string;
  directory: string;
  manifest_status: 'found' | 'informal' | 'missing';
  manifest_path: string | null;
  display_name: string;
  description: string;
  registered: boolean;
}

export interface StudioManifest {
  studio_id: string;
  manifest_status: 'found' | 'informal' | 'missing';
  directory: string;
  manifest_path: string | null;
  raw_content: string;
  frontmatter: Record<string, any> | null;
  sag_catalog: Array<{ raw: string }>;
}
