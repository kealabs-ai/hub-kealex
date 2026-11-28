def build_asaas_checkout_payload(tenant_id: str, customer_id: str, periodicidade: str,
                                plan_cfg: dict, app_url: str, next_due: str) -> dict:
    """Build a recurring hosted checkout request without cardholder data."""
    months = 3 if periodicidade == "trimestral" else 1
    discount = plan_cfg["value"] * months * 0.05 if periodicidade == "trimestral" else 0.0
    value = round(plan_cfg["value"] * months - discount, 2)
    cycle = "QUARTERLY" if periodicidade == "trimestral" else "MONTHLY"
    return {
        "customer": customer_id,
        "billingTypes": ["CREDIT_CARD"],
        "chargeTypes": ["RECURRENT"],
        "minutesToExpire": 1440,
        "externalReference": tenant_id,
        "callback": {
            "successUrl": f"{app_url}/pagamento-pendente?checkout=retorno",
            "cancelUrl": f"{app_url}/assinatura?checkout=cancelado",
            "expiredUrl": f"{app_url}/assinatura?checkout=expirado",
        },
        "items": [{"name": plan_cfg["description"], "description": f"Assinatura {periodicidade}", "quantity": 1, "value": value}],
        "subscription": {"cycle": cycle, "nextDueDate": next_due},
    }
