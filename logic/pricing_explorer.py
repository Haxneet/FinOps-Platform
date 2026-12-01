
#Business logic for Module 1: Cloud Service Pricing Explorer.

from common.floci import client

#this function retrieves the AWS services supported by the floci pricing api
def get_available_services() -> list[dict]:

    #i am reusing the client factory from common/floci.py therefore i dont need to configure boto3 or the endpoint
    pricing = client("pricing")

    #a paginator retrieves all pages of api results rather than just the first page
    paginator = pricing.get_paginator("describe_services")

    services = []

    for page in paginator.paginate():

        #this adds the services from each response page into one list
        services.extend(page.get("Services", []))

    return services

#this function determines which configuration options are relevant to the selected service
"as each aws service has different pricing attributes"
def get_service_attributes(service_code: str) -> list[str]:

    services = get_available_services()

    for service in services:
        if service["ServiceCode"] == service_code:
            return service.get("AttributeNames", [])

    return []

#this function retrieves the possible values for a specific attributes
def get_attribute_values(
    service_code: str,
    attribute_name: str,
) -> list[str]:
    """Retrieve available values for a service attribute."""

    pricing = client("pricing")
    paginator = pricing.get_paginator("get_attribute_values")

    values = []

    for page in paginator.paginate(
        ServiceCode=service_code,
        AttributeName=attribute_name,
    ):
        for attribute in page.get("AttributeValues", []):
            values.append(attribute["Value"])

    return sorted(set(values))
