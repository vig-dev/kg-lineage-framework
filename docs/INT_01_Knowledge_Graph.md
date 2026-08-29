# INT_01 Knowledge Graph

`INT_01` is the Customer Profile Synchronisation interface:

```text
CCARE → ESB → BILLING
CCARE ← ESB ← BILLING
```

The mapping workbook contains 52 field mappings: 16 request fields on each request
leg and 10 response fields on each response leg. To keep the diagram readable, each
box groups the individual Field nodes that belong to the same application payload.
Every field named inside a box is still an individual node in the actual knowledge graph.

```mermaid
flowchart LR
    subgraph Request[Customer-profile request]
        direction LR
        CReq["CCARE request fields<br/>customerId<br/>msisdn<br/>billingAccountId<br/>customerType<br/>customerCategory<br/>customerStatus<br/>firstName<br/>lastName<br/>emailAddress<br/>preferredLanguage<br/>kycStatus<br/>servicePlanCode<br/>billingCycleDay<br/>creditClass<br/>activationDate<br/>customerAddress"]
        EReq["ESB canonical request fields<br/>customerId<br/>msisdn<br/>billingAccountId<br/>customerType<br/>customerCategory<br/>customerStatus<br/>firstName<br/>lastName<br/>emailAddress<br/>preferredLanguage<br/>kycStatus<br/>servicePlanCode<br/>billingCycleDay<br/>creditClass<br/>activationDate<br/>customerAddress"]
        BReq["BILLING request fields<br/>customerId<br/>msisdn<br/>billingAccountId<br/>accountType<br/>billingSegment<br/>accountStatus<br/>firstName<br/>lastName<br/>emailAddress<br/>languageCode<br/>kycVerificationStatus<br/>productOfferCode<br/>billingCycleDay<br/>creditClass<br/>activationDate<br/>billingAddress"]

        CReq -->|16 field mappings| EReq
        EReq -->|16 field mappings| BReq
    end

    subgraph Response[Billing synchronisation response]
        direction RL
        BResp["BILLING response fields<br/>billingAccountId<br/>accountStatus<br/>billingSegment<br/>creditClass<br/>creditLimit<br/>billingCycleDay<br/>accountCreatedTimestamp<br/>syncStatus<br/>errorCode<br/>errorMessage"]
        EResp["ESB response fields<br/>billingAccountId<br/>billingAccountStatus<br/>billingSegment<br/>creditClass<br/>creditLimit<br/>billingCycleDay<br/>accountCreatedTimestamp<br/>syncStatus<br/>errorCode<br/>errorMessage"]
        CResp["CCARE response fields<br/>billingAccountId<br/>billingAccountStatus<br/>billingSegment<br/>creditClass<br/>creditLimit<br/>billingCycleDay<br/>billingAccountCreatedAt<br/>billingSyncStatus<br/>billingSyncErrorCode<br/>billingSyncErrorMessage"]

        BResp -->|10 field mappings| EResp
        EResp -->|10 field mappings| CResp
    end

    Rule["Key transformation rule<br/>CCARE.customerCategory = VIP<br/>→ ESB.customerCategory = PREMIUM<br/>→ BILLING.billingSegment = PREMIUM_POSTPAID"]
    EReq -. applies to .-> Rule

    classDef request fill:#dcfce7,stroke:#16a34a,color:#111827
    classDef response fill:#dbeafe,stroke:#2563eb,color:#111827
    classDef rule fill:#fef3c7,stroke:#d97706,color:#111827
    class CReq,EReq,BReq request
    class BResp,EResp,CResp response
    class Rule rule
```

## Essential graph relationships

The actual NetworkX graph stores each listed field separately. For each mapping-sheet
row, it creates this relationship:

```text
Source Field ──FIELD_MAPS_TO_FIELD──> Target Field
                    │
                    ├─ transformation rule
                    ├─ mapping type
                    ├─ source mandatory flag
                    └─ target mandatory flag
```

For example, the key RCA path is:

```text
CCARE.customerCategory
  → ESB.customerCategory
  → BILLING.billingSegment
```

The response mappings are included as separate message layers because the same business
field can appear in both a request and a response. This keeps the legacy ESB flow clear
without drawing 52 crossing arrows in a single diagram.

The detailed source of truth is the
[INT_01 legacy mapping workbook](../data/legacy_artifacts/mapping_sheets/INT_01_Legacy_ESB_Mapping_Sheets.xlsx).
