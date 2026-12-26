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
