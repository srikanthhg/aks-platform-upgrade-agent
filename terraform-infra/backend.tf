terraform {
  backend "azurerm" {
    resource_group_name  = "myRG"
    storage_account_name = "myaksupgradeagent"
    container_name       = "tfstate"
    key                  = "terraform.tfstate"
    # use_azuread_auth     = true
  }
}