# Geometric contract

Coordinates are in bp. Equality tolerates 0.01 bp. “Above” requires 36 bp between shape boundaries. All rows described as forward have strictly increasing x. A sibling column may have two or more members. The equal spacing of branches and the precise vertical position of a fan center are aesthetic preferences. Horizontal mirrors of a fan are distinct from the drawn reference and fail its direction check.

| Template | Structural test | Required geometry |
|---|---|---|
| 1 | Maximal unbranched path starting at a place, at least three vertices | Forward row in path order |
| 2 | Same path starting at a transition | Forward row in path order |
| 3 | Place with multiple distinct outgoing transitions | Transition column to its right |
| 4 | Place with multiple distinct incoming transitions | Transition column to its left |
| 5 | Transition with multiple distinct outgoing places | Place column to its right |
| 6 | Transition with multiple distinct incoming places | Place column to its left |
| 7 | Place split and place join with exactly two single-entry/single-exit transition branches | Branch column between endpoints, both endpoints vertically centered on the branches |
| 8 | Corresponding transition split and join with place branches | Same centered diamond |
| 9 | Directed four-ring with a workflow-oriented isolated return transition | Forward three-node row, return above its middle in the same column |
| 10 | Same ring | Lower return |
| 11 | Corresponding six-ring | Forward five-node row, return above its middle place in the same column |
| 12 | Same ring | Lower return |
| 13 | Through transition → place → transition and an isolated reciprocal transition at the shared place | Forward through row, reciprocal transition beneath the place in its column, distinct left/right attachments |
| 14 | Same reciprocal motif | Upper reciprocal transition |
| 15 | Through row with a four-node side loop meeting it only at the shared place | Through row left to right, three loop nodes on an upper row in reverse directed order, corresponding columns aligned |
| 16 | Same side loop | Lower loop row |
| 17 | Through row with a six-node side loop at its shared place | Five loop nodes on an upper row in reverse directed order. The middle three align with the through row |
| 18 | Same side loop | Lower loop row |

Ring detection uses induced directed rings of bounded size. For the shared-place family the loop's internal vertices must be isolated from the rest of the workflow. Additional context can attach at the anchor and through transitions. The two orientations of each motif are alternatives. A selected side applies locally. Unresolvable context, a rank or row conflict, user overrides, or failed geometry verification can prevent application. Centering, ordering and side checks refer to the final routed drawing. Side placement uses local relations. Optional lane clearance and compactness may be sacrificed.

The JSON placement decision and observed compliance answer separate questions. A rejected preference can happen to hold geometrically. Each accepted instance must pass all checks, while a partial match has at least one passing and one failing check. A detected structure without a usable orientation has no geometric claim.
