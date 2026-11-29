export type WorkflowResponse={thread_id:string;status:string;paused:boolean;next_nodes:string[];interrupt:unknown[];state:Record<string,any>};
export type StartPayload={resource_group:string;cluster_name:string;target_version:string;subscription_id?:string;dry_run:boolean;max_surge:string};
export type SchedulePayload=StartPayload & {scheduled_at:string;timezone_name:string};
export type ScheduledUpgrade={id:string;payload:StartPayload;scheduled_at:string;timezone_name:string;created_by:string;status:string;workflow_thread_id?:string|null;error?:string|null;created_at:string;dispatched_at?:string|null};
export type AuditEvent={id:number;event_time:string;event_type:string;actor:string;details:Record<string,unknown>};
