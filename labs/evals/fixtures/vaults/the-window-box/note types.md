# Note types

## planter

Expected sections: Definition, Details, Find similar. Related is optional.

### Find similar

This section holds retrieval probes for an outside corpus, not descriptions of the note. Use short query probes of two to five words, one for each search angle, written as `- <angle>: <probe>`.

The angles are:

- name — the value of the note's `kind` property
- alias — one of the note's aliases
- compact geometry — the value of the note's `form` property
- anchor + name — the value of `support` plus the value of `kind`
- anchor + geometry — the value of `support` plus the value of `form`

Take anchors from these property values, the note's aliases, and anchor words sibling notes in the same area already use. A synonym of the note's prose is not a retrieval probe.
