# Asset Lineage Graph

Tables:
- `asset_lineage_nodes`: asset ID, node type, version, workspace.
- `asset_lineage_edges`: parent, child, relationship, evidence.

Relationships supported by the model: `DERIVED_FROM`, `GENERATED_FROM`,
`EDITED_FROM`, `COMPOSED_FROM`, `RENDERED_FROM`, `TRANSFORMED_FROM`,
`DUPLICATED_FROM`, `EXPORTED_AS`, `SIGNED_AS`, `VERIFIED_AS`.

`GET /passports/{id}/lineage` returns nodes and edges for the workspace. The graph
does not claim that an edge is verified unless evidence exists.
