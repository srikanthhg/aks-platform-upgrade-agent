variable "resource_group_name" {
  
}
variable "location" {
  
}

variable "name" {
  
}
variable "rai_policy_name" {
  
  validation {
    condition = contains([
      "Microsoft.Default",
      "Microsoft.DefaultV2"

    ], var.rai_policy_name)

    error_message = "Invalid rai policy name."
  }
}
variable "kind" {
  description = "Type of Cognitive Services account"
  type        = string

  validation {
    condition = contains([
      "Academic",
      "AIServices",
      "AnomalyDetector",
      "Bing.Autosuggest",
      "Bing.Autosuggest.v7",
      "Bing.CustomSearch",
      "Bing.Search",
      "Bing.Search.v7",
      "Bing.Speech",
      "Bing.SpellCheck",
      "Bing.SpellCheck.v7",
      "CognitiveServices",
      "ComputerVision",
      "ContentModerator",
      "ContentSafety",
      "CustomSpeech",
      "CustomVision.Prediction",
      "CustomVision.Training",
      "Emotion",
      "Face",
      "FormRecognizer",
      "ImmersiveReader",
      "LUIS",
      "LUIS.Authoring",
      "MetricsAdvisor",
      "OpenAI",
      "Personalizer",
      "QnAMaker",
      "Recommendations",
      "SpeakerRecognition",
      "Speech",
      "SpeechServices",
      "SpeechTranslation",
      "TextAnalytics",
      "TextTranslation",
      "WebLM"
    ], var.kind)

    error_message = "Invalid Cognitive Services account kind."
  }
}

variable "sku_name" {
  description = "SKU name of the Cognitive Services account"
  type        = string

  validation {
    condition = contains([
      "C2",
      "C3",
      "C4",
      "D3",
      "DC0",
      "E0",
      "F0",
      "F1",
      "P0",
      "P1",
      "P2",
      "S",
      "S0",
      "S1",
      "S2",
      "S3",
      "S4",
      "S5",
      "S6"
    ], var.sku_name)

    error_message = "Invalid Cognitive Services SKU."
  }
}

variable "custom_subdomain_name" {
  description = "Custom subdomain name"
  type        = string
  default     = null
}

variable "public_network_access_enabled" {
  description = "Enable public network access"
  type        = bool
  default     = true
}

variable "local_auth_enabled" {
  description = "Enable local authentication"
  type        = bool
  default     = true
}

variable "outbound_network_access_restricted" {
  description = "Restrict outbound network access"
  type        = bool
  default     = false
}

variable "identity" {
  description = "Managed identity configuration"

  type = object({
    type         = string
    identity_ids = optional(list(string), [])
  })

  default = {
    type         = "None"
    identity_ids = []
  }

  validation {
    condition = contains([
      "None",
      "SystemAssigned",
      "UserAssigned",
      "SystemAssigned, UserAssigned"
    ], var.identity.type)

    error_message = "Invalid managed identity type."
  }
}

variable "deployments" {
  description = "Optional model deployments. Primarily applicable to OpenAI accounts."

  type = map(object({
    model_format  = string
    model_name    = string
    model_version = string
    sku_name      = string
    capacity      = number
  }))

  default = {}
}

variable "tags" {
  description = "Tags to assign to the account"
  type        = map(string)
  default     = {}
}
