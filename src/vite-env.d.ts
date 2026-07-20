/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_MAPILLARY_ACCESS_TOKEN?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

