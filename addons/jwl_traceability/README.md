# Jewelry Manufacturing Traceability Module

## Overview

The `jwl_traceability` module provides comprehensive traceability for jewelry manufacturing with multi-source scrap provenance tracking and Winter (Cardano) blockchain anchoring.

## Features

- **Multi-source scrap provenance**: Track origins of scrap lots from metal lots, piece serials, casting lots, or external sources
- **Compliance backbone**: Enforced fixed steps (Material Declaration, Melting, Serialization, Assay, Custody Transfer, Sale)
- **Flexible routing**: Custom operations between compliance steps
- **Blockchain anchoring**: Winter backend integration via outbox pattern (async)
- **Custom Assay/Hallmark**: No dependency on Quality module
- **Outbox queue**: Non-blocking blockchain integration

## Installation

1. Copy the `jwl_traceability` folder to your Odoo addons directory
2. Update the app list in Odoo
3. Install the module

## Configuration

1. Go to **Jewelry Traceability > Configuration**
2. Set Winter API Base URL (e.g., `https://api.winter.io`)
3. Set Winter API Key
4. Configure other settings as needed:
   - Origin weight tolerance (default: ±0.5g)
   - Assay document requirement
   - Token name max bytes (default: 32)

## Main User Flows

### Flow 1: Create Scrap Lot and Link Origins
1. Create/select a scrap lot in Inventory
2. Mark it as "Is Jewelry Scrap"
3. Open the lot and go to Origins tab
4. Click "Link Origins" wizard
5. Add origin lines (metal lot, piece serial, casting lot, or external)
6. Allocate weights to match lot weight
7. Save

### Flow 2: Melting Work Order
1. Create Manufacturing Order with routing template
2. Start Melting work order
3. Select scrap lots (system validates origins are complete)
4. Complete work order → creates TRANSFORMATION event in outbox

### Flow 3: Serialization
1. Complete Serialization work order
2. Assign piece serial and token name (max 32 bytes)
3. Complete → creates OBJECT/MINT event in outbox
4. Cron job processes event and mints token

### Flow 4: Assay/Hallmark
1. Create Assay Report for piece asset
2. Upload assay document
3. Mark as PASSED → creates TRANSFORMATION event

### Flow 5: Custody Transfer
1. Validate delivery picking
2. System automatically creates TRANSACTION event

### Flow 6: Sale (if accounting installed)
1. Post customer invoice
2. System automatically creates TRANSACTION event

## Technical Details

- **Outbox Pattern**: All blockchain calls go through `jwl.trace.event` model
- **Cron Job**: Runs every 2 minutes to process pending events
- **Retry Logic**: Exponential backoff, max retries configurable
- **Token Minting**: Only for finished pieces (OBJECT events)
- **Recreate**: TRANSFORMATION and TRANSACTION events use recreate endpoint

## Security

- **Operator**: Can edit origins, run work orders
- **Supervisor**: Can manage assets and assay reports
- **Traceability Manager**: Full access except outbox override
- **Integration Ops**: Can override outbox events

## Dependencies

- `base`
- `stock`
- `mrp`
- `mail` (optional)
- `account` (optional, for sale events)

## License

LGPL-3

