// Short names for the generated API types (D-064). All data is synthetic.
import type { components } from "./schema";

type Schemas = components["schemas"];

export type Verdict = Schemas["VerdictEnum"];
export type Role = Schemas["RolesEnum"];
export type JobVerdict = Schemas["JobVerdict"];
export type JobCompliance = Schemas["JobCompliance"];
export type JobCoverage = Schemas["JobCoverage"];
export type Line = Schemas["Line"];
export type Shortage = Schemas["Shortage"];
export type DeliveryRisk = Schemas["Risk"];
export type JobChange = Schemas["JobChange"];
export type DeliveryUpdate = Schemas["DeliveryUpdate"];
export type DeliveryStatus = Schemas["DeliveryStatus"];
export type WorkCenter = Schemas["WorkCenter"];
export type Check = Schemas["Check"];
export type RunningOver = Schemas["RunningOver"];
export type Rule = Schemas["Rule"];
export type Substitution = Schemas["Substitution"];
export type SubstitutionDetail = Schemas["SubstitutionDetail"];
export type SessionUser = Schemas["SessionUser"];

/** Every status value the API can send, from the generated enums. */
export type Status =
  | Verdict
  | Schemas["JobComplianceStatusEnum"]
  | Schemas["JobCoverageStatusEnum"]
  | Schemas["LineStatusEnum"]
  | Schemas["RuleResultStatusEnum"]
  | Schemas["SubstitutionStatusEnum"]
  | Schemas["ResultEnum"];
