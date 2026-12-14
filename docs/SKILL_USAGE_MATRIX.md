# Skill Usage Matrix

Installed with:

```
npx -y skills@latest add vercel-labs/agent-skills --agent '*' -y
```

Location: `.agents/skills/` in this project (universal, symlinked for Claude Code and Eve).
The command reported "Done!" and the directories exist. Review before use: skills run with
full agent permissions.

| Skill | Source | Purpose | Phase | Installed | Verified / used |
|---|---|---|---|---|---|
| vercel-react-best-practices | vercel-labs/agent-skills | React and Next.js patterns | Frontend | Yes | Available; not read in this pass |
| vercel-composition-patterns | vercel-labs/agent-skills | Component composition | Frontend | Yes | Available; not read in this pass |
| web-design-guidelines | vercel-labs/agent-skills | UI and accessibility review | Frontend | Yes | Available; not read in this pass |
| vercel-optimize | vercel-labs/agent-skills | Performance review | Frontend | Yes | Not used |
| vercel-react-view-transitions | vercel-labs/agent-skills | View transitions | Frontend | Yes | Not used |
| vercel-react-native-skills | vercel-labs/agent-skills | React Native | Mobile | Yes | Not used (Capacitor, not React Native) |
| deploy-to-vercel | vercel-labs/agent-skills | Deployment | Deployment | Yes | Not used; no deploy without owner approval |
| vercel-cli-with-tokens | vercel-labs/agent-skills | CLI auth | Deployment | Yes | Not used |
| writing-guidelines | vercel-labs/agent-skills | Prose quality | Docs | Yes | Applied to the new documents |
| frontend-design | Account skill | Visual direction and restraint | Frontend | Already available | **Read and applied**: one accent colour, one type family, sentence case, no decorative stats, motion only on state change |
| tailwind-design-system | Account skill | Token-based styling | Frontend | Already available | Applied as CSS variables in `globals.css` |
| nodejs-backend-patterns | Account skill | Service structure | Backend | Already available | Available; not read in this pass |
| python-testing-patterns | Account skill | Pytest structure | Testing | Already available | Applied to `tests/test_workflow.py` (fixtures, patched executors) |
| test-driven-development | Account skill | Red-green-refactor | Testing | Already available | Available; tests were written after the service |
| systematic-debugging | Account skill | Root-cause method | Debugging | Already available | Used for the LLM timeout: measured the model, then added a measured fallback |
| verification-before-completion | Account skill | Evidence before claims | All | Already available | Applied: pytest and build run before this report |
| security-review | Account skill | Vulnerability review | Security | Already available | Applied manually; see `SECURITY_REVIEW.md` |
| webapp-testing / playwright-e2e-tests | Account skill | Browser tests | Testing | Already available | Not run in this pass |
| writing-plans / executing-plans | Account skill | Multi-step work | Planning | Already available | Plan kept in `INTEGRATION_PLAN.md` |
| performance | Account skill | Web performance | Frontend | Already available | Not measured in this pass |
| better-auth-best-practices | Account skill | Auth setup | Auth | Already available | Not applicable; CreatorOS uses its own JWT auth |
| brainstorming | Account skill | Creative exploration | Planning | Already available | Not used |
| documentation-writer | Account skill | Diátaxis docs | Docs | Already available | Structure followed for the six reports |
| humanizer | Account skill | Remove AI prose tells | Docs | Already available | Applied to the new documents |
| gravitas | Account skill | Verified engineering loop | All | Already available | Not loaded; the same checks were run directly |

## Skills from OpenMontage

`reference/OpenMontage/skills/` contains production skills (pipelines, creative, core, meta).
They are AGPL-3.0. **Not imported.** Their stage order informed `services/workflow.py`;
no file was copied. See `THIRD_PARTY_LICENSE_AUDIT.md`.

## Duplicate check

The Vercel package overlaps with account skills already present
(`web-design-guidelines`, React guidance). The Vercel copies were installed because the
brief names them explicitly. No other duplicate was installed.
