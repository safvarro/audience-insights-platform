export type DataSource = string;

export type FeatureKey = "audiences" | "ai-chat";

declare global {
  interface CustomJwtSessionClaims {
    metadata?: {
      dataSource?: DataSource;
      admin?: boolean;
      featureAccess?: Partial<Record<FeatureKey, boolean>>;
    };
  }
}

export {};
