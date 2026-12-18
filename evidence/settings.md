# Band settings read back before the dispatch of run C

Read 2026-12-18T07:39Z, one minute before the dispatch (07:40:17Z). band 0.6.3; codex-cli 0.177.4.
The sections below are the tools' own output, unedited except for the account handle in front of each seat name.

## runtime defaults
{
  "compact_at_tokens": null,
  "permission_timeout_secs": 5,
  "resume": null,
  "idle_secs": 14400,
  "question_timeout_secs": 10,
  "room_activity": "tools",
  "room_owner_approvals": false,
  "docker_sandbox": null,
  "developer_network_destinations": [],
  "production_network_access": null,
  "local_platform_bridge": null,
  "local_platform_origin": null,
  "provider_executables": {
    "claude": "/usr/local/bin/claude",
    "codex": "/usr/local/bin/codex"
  },
  "provider_executable_selections": {
    "revision": 2,
    "entries": {
      "claude": {
        "path": "/usr/local/bin/claude",
        "origin": "automatic",
        "provider": "claude",
        "observed_version": "2.1.346",
        "selected_at_ms": 1797324510411
      },
      "codex": {
        "path": "/usr/local/bin/codex",
        "origin": "automatic",
## lead instructions
instructions: set
  source: lead.md
## lead template
template default
  transport: codex-app-server
  provider: codex
  command: 
  arguments: 0
  workspace: (redacted)
## lead access
create_hosted_agents: off (set for this agent)
manage_agent_runtimes: off (set for this agent)
manage_teams: off (set for this agent)
create_chats: off (set for this agent)
rename_chats: off (set for this agent)
send_as_owner: off (set for this agent)
manage_chat_agents: on (set for this agent)
manage_chat_people: off (set for this agent)
manage_folders: off (set for this agent)
delete_folders: off (set for this agent)
integrations: off (set for this agent)
provider_programs: off (set for this agent)
routines: off (set for this agent)
chat_access: own (set for this agent)
## builder instructions
instructions: set
  source: builder.md
## builder template
template default
  transport: codex-app-server
  provider: codex
  command: 
  arguments: 0
  workspace: (redacted)
## builder access
create_hosted_agents: off (set for this agent)
manage_agent_runtimes: off (set for this agent)
manage_teams: off (set for this agent)
create_chats: off (set for this agent)
rename_chats: off (set for this agent)
send_as_owner: off (set for this agent)
manage_chat_agents: off (set for this agent)
manage_chat_people: off (set for this agent)
manage_folders: off (set for this agent)
delete_folders: off (set for this agent)
integrations: off (set for this agent)
provider_programs: off (set for this agent)
routines: off (set for this agent)
chat_access: own (set for this agent)
## specialist instructions
instructions: set
  source: specialist.md
## specialist template
template default
  transport: codex-app-server
  provider: codex
  command: 
  arguments: 0
  workspace: (redacted)
## specialist access
create_hosted_agents: off (set for this agent)
manage_agent_runtimes: off (set for this agent)
manage_teams: off (set for this agent)
create_chats: off (set for this agent)
rename_chats: off (set for this agent)
send_as_owner: off (set for this agent)
manage_chat_agents: off (set for this agent)
manage_chat_people: off (set for this agent)
manage_folders: off (set for this agent)
delete_folders: off (set for this agent)
integrations: off (set for this agent)
provider_programs: off (set for this agent)
routines: off (set for this agent)
chat_access: own (set for this agent)
## examiner instructions
instructions: set
  source: examiner.md
## examiner template
template default
  transport: codex-app-server
  provider: codex
  command: 
  arguments: 0
  workspace: (redacted)
## examiner access
create_hosted_agents: off (set for this agent)
manage_agent_runtimes: off (set for this agent)
manage_teams: off (set for this agent)
create_chats: off (set for this agent)
rename_chats: off (set for this agent)
send_as_owner: off (set for this agent)
manage_chat_agents: off (set for this agent)
manage_chat_people: off (set for this agent)
manage_folders: off (set for this agent)
delete_folders: off (set for this agent)
integrations: off (set for this agent)
provider_programs: off (set for this agent)
routines: off (set for this agent)
chat_access: own (set for this agent)
## Seats connected (band agent list)
lead [lead-9a7d2d71] Connected running=true
builder [builder-75e167f6] Connected running=true
specialist [specialist-07fbb2df] Connected running=true
examiner [examiner-5d6966c7] Connected running=true

## Host

Port 8080 had no listener. The folders of earlier runs under the same parent were owned by root with mode 700
until this run's final report, so no seat could read them. 8 CPUs, 31 GiB memory.
