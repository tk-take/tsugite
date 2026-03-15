# Design: [機能名]

## Architecture Decision

[architecture.md の方針に対して、この機能固有の判断があれば記載]

## API Endpoints

### POST /api/v1/[resource]

**Request**
\`\`\`json
{
"field": "type"
}
\`\`\`

**Response 200**
\`\`\`json
{
"data": {}
}
\`\`\`

**Error Cases**
| Status | Code | 条件 |
|--------|------|------|
| 400 | VALIDATION_ERROR | ... |
| 409 | ALREADY_EXISTS | ... |

## Data Model

\`\`\`sql
CREATE TABLE [table_name] (
id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
-- ...
created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
deleted_at TIMESTAMPTZ
);
\`\`\`

## Sequence Diagram

\`\`\`
[Mermaid または テキストで記載]
\`\`\`

## Error Handling

[この機能固有のエラーハンドリング方針]

## Security Considerations

[この機能固有のセキュリティ注意点]
