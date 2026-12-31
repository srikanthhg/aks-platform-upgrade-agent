variable "resource_group_name" {
  description = "Resource group for the Cognitive Services account."
  type        = string
}

variable "location" {
  description = "Azure region for the Cognitive Services account."
  type        = string
}

variable "name" {
  description = "Cognitive Services account name."
  type        = string
}

variable "rai_policy_name" {
  description = "Responsible AI policy assigned to model deployments."
  type        = string
  default     = null
  nullable    = true
  validation {
    condition     = var.rai_policy_name == null || contains(["Microsoft.Default", "Microsoft.DefaultV2"], var.rai_policy_name)
    error_message = "rai_policy_name must be Microsoft.Default, Microsoft.DefaultV2, or null."
  }
}

variable "kind" {
  description = "Cognitive Services account kind."
  type        = string
  validation {
    condition = contains([
      "Academic", "AIServices", "AnomalyDetector", "Bing.Autosuggest", "Bing.Autosuggest.v7",
      "Bing.CustomSearch", "Bing.Search", "Bing.Search.v7", "Bing.Speech", "Bing.SpellCheck",
      "Bing.SpellCheck.v7", "CognitiveServices", "ComputerVision", "ContentModerator",
      "ContentSafety", "CustomSpeech", "CustomVision.Prediction", "CustomVision.Training",
      "Emotion", "Face", "FormRecognizer", "ImmersiveReader", "LUIS", "LUIS.Authoring",
      "MetricsAdvisor", "OpenAI", "Personalizer", "QnAMaker", "Recommendations",
      "SpeakerRecognition", "Speech", "SpeechServices", "SpeechTranslation", "TextAnalytics",
      "TextTranslation", "WebLM"
    ], var.kind)
    error_message = "Unsupported Cognitive Services account kind."
  }
}

variable "sku_name" {
  description = "Cognitive Services account SKU."
  type        = string
}

variable "custom_subdomain_name" {
  description = "Custom subdomain name."
  type        = string
  default     = null
  nullable    = true
}

variable "public_network_access_enabled" {
  description = "Enable public network access."
  type        = bool
  default     = true
}

variable "local_auth_enabled" {
  description = "Enable key-based local authentication."
  type        = bool
  default     = true
}

variable "outbound_network_access_restricted" {
  description = "Restrict outbound network access."
  type        = bool
  default     = false
}

variable "identity" {
  description = "Managed identity configuration."
  type = object({
    type         = string
    identity_ids = optional(list(string), [])
  })
  default = {
    type         = "None"
    identity_ids = []
  }
  validation {
    condition = contains(["None", "SystemAssigned", "UserAssigned", "SystemAssigned, UserAssigned"], var.identity.type) && (
      contains(["None", "SystemAssigned"], var.identity.type) ? length(var.identity.identity_ids) == 0 : length(var.identity.identity_ids) > 0
    )
    error_message = "Use no identity_ids for None or SystemAssigned; provide identity_ids for UserAssigned identity modes."
  }
}

variable "deployments" {
  description = "Optional model deployments."
  type = map(object({
    model_format  = string
    model_name    = string
    model_version = string
    sku_name      = string
    capacity      = number
  }))
  default = {}
  validation {
    condition     = alltrue([for deployment in values(var.deployments) : deployment.capacity > 0])
    error_message = "Every OpenAI deployment capacity must be greater than zero."
  }
}

variable "tags" {
  description = "Tags applied to the Cognitive Services account."
  type        = map(string)
  default     = {}
}

variable "enable_private_endpoint" {
  description = "Create a private endpoint for PostgreSQL instead of delegated-subnet VNet integration."
  type        = bool
  default     = true
}
variable "private_endpoint_location" {
  description = "Region of the VNet that holds the private endpoint."
  type        = string
}
variable "pe_subnet_id" {
  description = "Subnet ID for the PostgreSQL private endpoint."
  type        = string
}
variable "private_endpoint_name" {
  description = "Private endpoint name."
  type        = string
}
variable "private_service_connection_name" {
  description = "Private service connection name."
  type        = string
}
variable "subresource_names" {
  description = "Private Link subresource names."
  type        = list(string)
  default     = ["account"]
}
variable "is_manual_connection" {
  description = "Whether the private service connection requires manual approval."
  type        = bool
  default     = false
}
variable "postgres_dns_zone_group_name" {
  description = "Private DNS zone group name."
  type        = string
}
variable "private_dns_zone_name" {
  description = "Fully qualified private DNS zone name appropriate for the selected PostgreSQL networking mode."
  type        = string
  validation {
    condition     = endswith(var.private_dns_zone_name, ".privatelink.openai.azure.com")
    error_message = "The PostgreSQL private DNS zone must end with .privatelink.openai.azure.com."
  }
}
variable "private_dns_zone_virtual_network_link_name" {
  description = "Name of the private DNS zone VNet link."
  type        = string
}
variable "virtual_network_id" {
  description = "VNet resource ID linked to the PostgreSQL private DNS zone."
  type        = string
}