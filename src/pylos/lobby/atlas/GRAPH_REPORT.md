# Graph Report - multi-agent-system-51a44f  (2026-12-30)

## Corpus Check
- 287 files · ~234,605 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: .woff2 9, (none) 6, .css 2)

## Summary
- 4164 nodes · 10633 edges · 245 communities (165 shown, 80 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 1221 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `fa2e72d7`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- JsonLinesFile
- handover_job.py
- schedule_web.py
- event
- test_admin.py
- InstanceLock
- Kế hoạch cập nhật 01/11/2026: tách PyloS, giao diện mới, web người dùng đầy đủ, phân quyền, Google Lịch tự động
- MessageFilter
- Settings
- split_message
- test_desktop.py
- Envelope
- HistoryStore
- qr_login.py
- check_url
- Desktop
- catalog.py
- AgentKeys
- admin_page.js
- create_app
- agent_tools/__init__.py
- Apartment
- Settings
- steps
- 4. Các bước
- test_media_fetch.py
- common.ps1
- pytest
- LongTermMemory
- test_send_file.py
- test_conversation.py
- test_documents_flow.py
- PersonalZalo
- Đưa bản đồ vùng vào thẳng graphify — kế hoạch chi tiết
- Tasks: [FEATURE NAME]
- gemini_agent.py
- Bản đồ vùng — hướng dẫn sửa lại cho dễ đọc
- 3. Phần A — sửa code Python (`region_map.py`)
- speckit-analyze/SKILL.md
- auto_update.py
- GroupStore
- test_web_reader.py
- documents.py
- test_agent.py
- test_transient_errors_are_retried_but_others_are_not
- Turn
- AdminContext
- google_login.py
- ZaloClient
- GeminiAgent
- command_line.py
- AgentProfile
- run_polling
- MemoryDataStore
- Bot
- KeyEntry
- httpx
- steps
- test_handover.py
- test_vps_supervisor.py
- Natural chat as Lila
- reader.py
- call_trace.py
- incoming_message.py
- os
- test_filter.py
- conftest.py
- Execution Steps
- test_google_login.py
- web_reader.py
- test_growth.py
- test_personal.py
- Feature Specification: [FEATURE NAME]
- now_ms
- Việc chủ VPS làm một lần (user `em` và `pylos` không tự làm được)
- PromptBuilder
- test_documents.py
- test_assign_events.py
- test_web_fixes.py
- Ba vai trò: basic-user, leader, owner
- Examples: times I should have stayed quiet
- test_web_fallback.py
- fence/SYSTEM.md
- test_schedule_tool.py
- message_handler.py
- speckit-plan/SKILL.md
- ImageAgent
- test_central_clock.py
- gateway (bot chạy nền)
- settings_lookup
- SYSTEM.md
- zalo-assistant-bot
- mention_tags.py
- .login
- owner_commands.py
- 4. Phần B — phần JavaScript/CSS chèn vào `graph.html`
- instructions.py
- AgentBrains
- create_image.py
- Cách dùng bot trên Zalo
- ToolContext
- test_entrypoints.py
- speckit-specify/SKILL.md
- speckit-tasks/SKILL.md
- Core Principles
- Core Principles
- message_filter.py
- test_paths.py
- Implementation Plan: [FEATURE]
- writer.py
- test_regions_file.py
- speckit-checklist/SKILL.md
- server_client.py
- IncomingMessage
- speckit-clarify/SKILL.md
- speckit-implement/SKILL.md
- speckit-constitution/SKILL.md
- Any
- [CHECKLIST TYPE] Checklist: [FEATURE NAME]
- Model keys
- test_model_calls.py
- AdminDevices
- files.py
- check_secrets.py
- test_zalo_qr_login_saves_session_and_enables_personal
- test_personal_media.py
- AgentRegistry
- admin_web_server.py
- 5. Phần C — kiểm thử
- PyloS — rules for Claude Code
- filter.py
- test_chat_room.py
- FakeClock
- cdn
- test_tavily.py
- Any
- backends
- test_bot_split.py
- ScheduleBook
- chat_room.py
- ChatRoom
- personal_account.py
- test_send_image.py
- test_self_review.py
- glossary_terms.py
- RoomStore
- Kế hoạch: Server Bot Zalo chạy Agent (AI)
- message_handler.py
- Giao diện quản lý web (127.0.0.1:8081)
- _gemini
- test_agents_api.py
- dream.py
- AdminSessions
- trace_chat
- 12. Kế hoạch: file .exe mở giao diện quản lý bot (Windows)
- SelfReviewer
- tray_icon.py
- test_filter_apartment.py
- .ask
- cron_time.py
- agentLife
- test_no_web_coupling.py
- ._say
- COORDINATOR.md
- experiment.py
- ZaloError
- Khoa
- Mira
- reflection.py
- register
- CentralClock
- clip_words
- ReviewState
- editor.py
- self_tools.py
- .since
- Brain
- _TextExtractor
- memory_line
- _client
- request_path
- line_problem
- who

## God Nodes (most connected - your core abstractions)
1. `Settings` - 128 edges
2. `create_app()` - 107 edges
3. `event()` - 97 edges
4. `now_ms()` - 96 edges
5. `AgentProfile` - 77 edges
6. `Bot` - 75 edges
7. `ToolContext` - 71 edges
8. `ChatRoom` - 58 edges
9. `send()` - 56 edges
10. `JsonObjectFile` - 53 edges

## Surprising Connections (you probably didn't know these)
- `Hard rules` --references--> `migrate_to_city()`  [INFERRED]
  CLAUDE.md → src/pylos/lobby/dispatch/shared/userdata_paths.py
- `W1. Một kiểu đăng nhập (Gmail) + phân quyền Owner / Technician / User + gộp về một tên miền` --references--> `role()`  [INFERRED]
  src/pylos/management/managers/plans/KE-HOACH-CAP-NHAT-2026-11-01.md → tests/lobby/dispatch/test_roles.py
- `B6. Phía PyloS` --references--> `region_of()`  [INFERRED]
  src/pylos/management/owner/private_plans/graphify_regions_plan.md → tests/lobby/atlas/test_regions_file.py
- `P2. Đăng nhập Google riêng của PyloS` --references--> `id_token()`  [INFERRED]
  src/pylos/management/managers/plans/KE-HOACH-CAP-NHAT-2026-11-01.md → tests/management/owner/test_google_login.py
- `test_logging_without_console()` --calls--> `setup_logging()`  [INFERRED]
  tests/gate/side_gate/test_desktop.py → src/pylos/gate/main_gate/logs/log_files.py

## Import Cycles
- None detected.

## Communities (245 total, 80 thin omitted)

### Community 0 - "JsonLinesFile"
Cohesion: 0.09
Nodes (18): FailedStore, change(), change(), SeenStore, JsonLinesFile, done_file(), _failed(), test_group_leaders_persist_and_old_records_load() (+10 more)

### Community 1 - "handover_job.py"
Cohesion: 0.07
Nodes (44): blocked(), call_sync(), _check_status(), _client(), configured(), download_sync(), _explain(), json_request() (+36 more)

### Community 2 - "schedule_web.py"
Cohesion: 0.22
Nodes (15): _call(), _current_time(), ToolContext, _agenda(), _complete_task(), _config(), _create_event(), _create_task() (+7 more)

### Community 3 - "event"
Cohesion: 0.09
Nodes (59): event(), said(), send(), shift_bot(), test_agent_error_sends_apology(), test_allow_all_chats_answers_everywhere_but_deny_still_blocks(), test_allow_all_off_by_default(), test_assign_allowed_all_still_opens_everyone() (+51 more)

### Community 4 - "test_admin.py"
Cohesion: 0.06
Nodes (11): _NowTimer, test_bot_control_uses_gateway(), test_groups_list_includes_seen_but_not_allowed_chats(), test_long_term_memory_api_returns_md_files_of_that_chat(), test_memorydata_api_shows_filter_result_and_respects_history_switch(), test_model_retry_minutes_is_a_setting(), test_page_and_every_asset_it_links_are_served(), test_relaunch_admin_exits_for_systemd_or_spawns_new() (+3 more)

### Community 5 - "InstanceLock"
Cohesion: 0.10
Nodes (26): gui_running(), AlreadyRunning, InstanceLock, app_home(), _backup_for_huts(), _backup_userdata(), _city_old_running(), _clean_env() (+18 more)

### Community 6 - "Kế hoạch cập nhật 01/11/2026: tách PyloS, giao diện mới, web người dùng đầy đủ, phân quyền, Google Lịch tự động"
Cohesion: 0.11
Nodes (17): 0. Mốc ban đầu (đã kiểm tra ngày 01/11/2026), 1.1 PyloS đang phụ thuộc web ở những chỗ không liên quan tới giao lịch, 1.2 Web có hai tên miền và hai kiểu tài khoản, 1.3 Vì sao đồng bộ Google Lịch "mỗi giờ phải bấm lại, một lúc lại out", 1. Hiện trạng: những chỗ đang dính nhau và đang lỗi, 2. Quyết định đã chốt (hỏi lại người yêu cầu ngày 01/11/2026), 4. Web (quanlythoigian), 5. Thứ tự đưa lên production (+9 more)

### Community 8 - "Settings"
Cohesion: 0.17
Nodes (14): backup_dir(), export_bundle(), HandoverError, import_bundle(), _life_files(), _prune_backups(), read_manifest(), _skip() (+6 more)

### Community 9 - "split_message"
Cohesion: 0.13
Nodes (18): _blocks(), _max_prefix(), _merge(), split_message(), split_reply(), utf16_len(), test_code_block_and_list_stay_together(), test_line_paragraph_off() (+10 more)

### Community 10 - "test_desktop.py"
Cohesion: 0.06
Nodes (18): make_settings(), test_fallback_models_setting(), test_autostart_registry_roundtrip(), test_desktop_bot_actions_report_to_tray(), test_ensure_admin_token_writes_once(), test_env_template_keeps_data_inside_the_city(), test_frozen_child_gets_its_own_unpack_dir(), test_gateway_stops_bot_gracefully_with_flag() (+10 more)

### Community 11 - "Envelope"
Cohesion: 0.07
Nodes (22): Bus, InProcessBus, Envelope, EnvelopeLog, test_delivers_to_sync_and_async_handlers(), a(), test_failing_handler_does_not_block_others(), test_log_has_metadata_but_never_the_payload() (+14 more)

### Community 12 - "HistoryStore"
Cohesion: 0.24
Nodes (4): HistoryStore, 11.5 Bảo mật (quan trọng nhất của phần này), clear_history(), test_history_view_and_toggle()

### Community 13 - "qr_login.py"
Cohesion: 0.08
Nodes (19): _zalo_login(), on_update(), apply_session(), Cancelled, cookies_for(), QrLogin, QrLoginError, QrStatus (+11 more)

### Community 14 - "check_url"
Cohesion: 0.12
Nodes (6): check_url(), _forbidden(), fake_dns(), test_internal_or_odd_urls_are_blocked(), test_public_urls_are_allowed(), test_unresolvable_host_is_reported()

### Community 15 - "Desktop"
Cohesion: 0.10
Nodes (6): Desktop, watch(), work(), work(), update_flag_file(), AdminContext

### Community 16 - "catalog.py"
Cohesion: 0.18
Nodes (6): ModelCatalog, parse_keys(), _Raw, _split(), test_missing_file_means_every_model_uses_the_default_key(), test_shipped_model_keys_file_parses_and_lists_the_image_models()

### Community 17 - "AgentKeys"
Cohesion: 0.08
Nodes (13): ready(), ready(), today_vn(), StateStore, StatsStore, AgentKeys, status(), delete_agent() (+5 more)

### Community 18 - "admin_page.js"
Cohesion: 0.06
Nodes (105): W4. Giao diện web gộp: phần sử dụng đầy đủ + mục Tài khoản riêng + Quản trị theo quyền, ago(), api(), ApiError, applyTarget(), boot(), buildNav(), bytesText() (+97 more)

### Community 19 - "create_app"
Cohesion: 0.07
Nodes (41): create_app(), auth_options(), _base_url(), config_error(), devices(), google_begin(), google_callback(), google_poll() (+33 more)

### Community 20 - "agent_tools/__init__.py"
Cohesion: 0.09
Nodes (16): discover(), _load_external(), Tool, ToolRegistry, tools(), _gemini(), test_gemini_classify_requests_json_and_counts_tokens(), test_external_tools_are_loaded_and_broken_ones_skipped() (+8 more)

### Community 21 - "Apartment"
Cohesion: 0.11
Nodes (4): Apartment, _fit(), weight(), test_versions_keep_history_and_the_owner_can_edit_the_file()

### Community 22 - "Settings"
Cohesion: 0.09
Nodes (47): _admin(), _resume_bot(), clear_pid(), clear_standby(), _end_task(), follow_log(), format_status(), ago() (+39 more)

### Community 23 - "steps"
Cohesion: 0.06
Nodes (30): args, inputs, integration, spec, default, prompt, type, any (+22 more)

### Community 24 - "4. Các bước"
Cohesion: 0.15
Nodes (13): 4. Các bước, B0. Sao lưu và chốt phiên bản, B10. Kiểm bằng mắt, B11. Khi nâng cấp graphify, B12. Hoàn tất, B1. Tạo thư mục nguồn `SRC`, B2. Chuyển code từ `region_map.py` sang `SRC\regions\` (giữ nguyên hành vi), B3. Ba cách chia vùng (`zoning.py`) (+5 more)

### Community 25 - "test_media_fetch.py"
Cohesion: 0.16
Nodes (10): hut_media_dir(), MediaStore, _read_rows(), _write_rows(), store_file(), test_chat_id_cannot_escape_huts(), test_prune_removes_old_files_and_empty_dir(), test_save_prunes_expired_siblings() (+2 more)

### Community 26 - "common.ps1"
Cohesion: 0.16
Nodes (19): Find-SpecifyRoot(), Format-SpecKitCommand(), Get-CurrentBranch(), Get-FeaturePathsEnv(), Get-InvokeSeparator(), Get-NormalizedPriority(), Get-Python3Command(), Get-RepoRoot() (+11 more)

### Community 27 - "pytest"
Cohesion: 0.15
Nodes (15): AccessDenied, Actor, check_access(), _inside(), test_classify_leaves_room_for_thinking_and_reports_truncated_json(), city(), ok(), test_case_tricks_do_not_work_on_windows() (+7 more)

### Community 28 - "LongTermMemory"
Cohesion: 0.10
Nodes (14): _clip(), _entries(), LongTermMemory, MemoryError_, MemoryFile, _one_line(), _parse(), _terms() (+6 more)

### Community 29 - "test_send_file.py"
Cohesion: 0.15
Nodes (12): make_personal(), clean_watcher(), doc(), done(), FileApi, Resp, test_file_done_arriving_during_the_wait_is_picked_up(), test_group_chat_uses_group_endpoints_and_grid() (+4 more)

### Community 30 - "test_conversation.py"
Cohesion: 0.13
Nodes (36): agent(), bot_reply(), chat(), decide(), flt(), human(), msg(), passed() (+28 more)

### Community 31 - "test_documents_flow.py"
Cohesion: 0.15
Nodes (20): strip_fake_notes(), cdn(), docs(), DocZalo, FakingAgent, file_msg(), make(), NoFileZalo (+12 more)

### Community 32 - "PersonalZalo"
Cohesion: 0.14
Nodes (4): PersonalZalo, send(), send(), path()

### Community 33 - "Đưa bản đồ vùng vào thẳng graphify — kế hoạch chi tiết"
Cohesion: 0.22
Nodes (7): 0. Kết quả cần đạt, 1. Hiện trạng đã kiểm (không cần dò lại), 2. Kiến trúc sau khi sửa, 3. Định dạng chung: file phân vùng (`regions.json`), 5. Lỗi có thể xảy ra, 6. Thứ tự làm và điều kiện xong, Đưa bản đồ vùng vào thẳng graphify — kế hoạch chi tiết

### Community 34 - "Tasks: [FEATURE NAME]"
Cohesion: 0.07
Nodes (26): Dependencies & Execution Order, Format: `[ID] [P?] [Story] Description`, Implementation for User Story 1, Implementation for User Story 2, Implementation for User Story 3, Implementation Strategy, Incremental Delivery, MVP First (User Story 1 Only) (+18 more)

### Community 35 - "gemini_agent.py"
Cohesion: 0.10
Nodes (11): playground(), Agent, AgentReply, EchoAgent, _fails_over(), done(), _is_transient(), MediaRef (+3 more)

### Community 36 - "Bản đồ vùng — hướng dẫn sửa lại cho dễ đọc"
Cohesion: 0.17
Nodes (12): 0. Luật đã chốt, 1.1 Hai file liên quan, 1.2 Vì sao bản đồ hiện tại rối, 1.3 Cấu trúc `graph.html` của graphify (mẫu hiện tại, vis-network 9.1.6), 1. Hiện trạng (đọc trước khi sửa), 2.1 Trả khoảng cách về như cũ, 2.2 Chốt file đầu ra, 2.3 Tự vá lại sau mỗi lần graphify dựng lại (+4 more)

### Community 37 - "3. Phần A — sửa code Python (`region_map.py`)"
Cohesion: 0.22
Nodes (9): 3. Phần A — sửa code Python (`region_map.py`), A1. Bảng màu theo toà, A2. Loại nút → hình dạng, A3. Xếp trong toà: file chung cộng đồng đứng cạnh nhau, A4. Vị trí toà theo luồng chạy và khoảng cách, A5. Dữ liệu cộng đồng cho viền nét đứt, A6. Cấu trúc `PYLOS_LAYOUT` mới, A7. Dữ liệu cho bot (không đụng hình) (+1 more)

### Community 38 - "speckit-analyze/SKILL.md"
Cohesion: 0.08
Nodes (25): 1. Initialize Analysis Context, 2. Load Artifacts (Progressive Disclosure), 3. Build Semantic Models, 4. Detection Passes (Token-Efficient Analysis), 5. Severity Assignment, 6. Produce Compact Analysis Report, 7. Provide Next Actions, 8. Offer Remediation (+17 more)

### Community 39 - "auto_update.py"
Cohesion: 0.15
Nodes (20): _mark_good(), _rollback(), _drop_map_changes(), _find_uv(), _git(), hold_state(), install_libs(), last_good() (+12 more)

### Community 40 - "GroupStore"
Cohesion: 0.10
Nodes (17): GroupState, GroupStore, change(), _mtime(), 11.10 Cần bạn xác nhận trước khi làm, 11.11 Tiến độ (2026-10-22), 11.1 Mục tiêu, 11.2 Kiến trúc (+9 more)

### Community 41 - "test_web_reader.py"
Cohesion: 0.13
Nodes (24): html_response(), public_dns(), read(), search_call(), serve(), test_disabled_tool_cannot_be_called(), test_http_error_is_reported(), test_huge_page_is_cut_not_loaded_whole() (+16 more)

### Community 42 - "documents.py"
Cohesion: 0.17
Nodes (12): _check(), _create(), _edit(), _folder(), _guard(), _list(), _queue(), _read() (+4 more)

### Community 43 - "test_agent.py"
Cohesion: 0.20
Nodes (33): Turn, api_error(), chain_agent(), keyed_agent(), make_agent(), PerModel, response(), resting_agent() (+25 more)

### Community 44 - "test_transient_errors_are_retried_but_others_are_not"
Cohesion: 0.14
Nodes (8): KeyBook, test_reply_drops_thinking_when_model_rejects_it(), generate_content(), test_reply_retries_once_on_timeout(), generate_content(), test_transient_errors_are_retried_but_others_are_not(), generate_content(), __init__()

### Community 45 - "Turn"
Cohesion: 0.17
Nodes (16): FakeModels, FakeFiles, grounded(), make(), media_file(), test_expired_file_uri_uploads_again(), test_inline_budget_is_shared_across_turns(), test_large_photo_is_uploaded() (+8 more)

### Community 46 - "AdminContext"
Cohesion: 0.12
Nodes (8): health(), 4b. Lưu trữ `.txt` và workspace `.md`, history(), client(), seen(), test_http_remote_url_is_refused(), test_not_configured(), test_proxy_blocks_sensitive_paths()

### Community 47 - "google_login.py"
Cohesion: 0.18
Nodes (5): auth_url(), challenge(), decode_id_token(), exchange(), PendingLogins

### Community 48 - "ZaloClient"
Cohesion: 0.26
Nodes (3): _zalo_call(), ZaloClient, failed_action()

### Community 49 - "GeminiAgent"
Cohesion: 0.12
Nodes (4): _classify_json(), GeminiAgent, _usage_tokens(), test_a_client_given_directly_ignores_the_key_book()

### Community 50 - "command_line.py"
Cohesion: 0.06
Nodes (21): _attach_parent_console(), _build_agent(), _console(), ConsoleZalo, _health(), main(), _prepare_home(), _run() (+13 more)

### Community 51 - "AgentProfile"
Cohesion: 0.13
Nodes (5): hide_in_logs(), AgentProfile, AgentLife, perform(), NotReady

### Community 53 - "MemoryDataStore"
Cohesion: 0.11
Nodes (25): ArchivePlan, MemoryDataStore, memorydata(), Clock, lines(), say(), send(), test_archive_puts_summary_on_top_and_moves_old_day_to_lost_memory() (+17 more)

### Community 54 - "Bot"
Cohesion: 0.10
Nodes (4): RateLimiter, Bot, Job, test_rate_limiter_window()

### Community 55 - "KeyEntry"
Cohesion: 0.08
Nodes (13): KeyEntry, ModelCalls, CloudflareProvider, _describe(), GeminiProvider, _genai_client(), ImageResult, ModelCallError (+5 more)

### Community 56 - "httpx"
Cohesion: 0.17
Nodes (16): ctx_for(), FakeCalls, ok_json(), provider(), test_cloudflare_accepts_a_raw_image_response(), test_cloudflare_errors_are_clear_and_never_leak_the_token(), test_cloudflare_nsfw_false_positive_asks_the_model_to_rephrase(), test_cloudflare_sends_prompt_steps_and_token_and_decodes_base64() (+8 more)

### Community 57 - "steps"
Cohesion: 0.13
Nodes (14): jobs, test, name, on, pull_request, push, branches, run (+6 more)

### Community 58 - "test_handover.py"
Cohesion: 0.10
Nodes (20): clean_env(), make_side(), pair(), run_job(), running(), test_agents_and_their_personas_travel(), test_an_agents_life_travels_but_never_its_keys(), test_export_endpoint_returns_zip() (+12 more)

### Community 59 - "test_vps_supervisor.py"
Cohesion: 0.18
Nodes (12): make_settings(), test_api_server_returns_info_without_secrets(), test_bot_is_resumed_after_admin_restart_unless_stopped_by_hand(), test_collect_skips_systemd_on_non_systemd(), test_resume_respects_standby(), test_run_command_exits_in_standby(), test_standby_blocks_start_until_forced(), test_supervisor_value_is_validated() (+4 more)

### Community 60 - "Natural chat as Lila"
Cohesion: 0.17
Nodes (11): Habits, Humor, Layout of each reply, Natural chat as Lila, Nox, Patterns (from Vietnamese news-site comments, Nov 2026), Real examples from this person (read these first), Rules (+3 more)

### Community 61 - "reader.py"
Cohesion: 0.21
Nodes (8): _cell(), docx_to_markdown(), _is_item(), _paragraph_md(), read_slice(), read_text(), _runs_md(), _table_md()

### Community 62 - "call_trace.py"
Cohesion: 0.19
Nodes (7): CallTrace, _cut(), _output(), _part(), _plain(), serialize_contents(), _usage()

### Community 63 - "incoming_message.py"
Cohesion: 0.14
Nodes (5): parse_event(), parse_updates(), _to_ms(), run(), run()

### Community 64 - "os"
Cohesion: 0.16
Nodes (10): run_hidden(), code_version(), collect(), _git(), last_update_run(), _latest_remote(), _memory(), _systemd_state() (+2 more)

### Community 65 - "test_filter.py"
Cohesion: 0.23
Nodes (24): agent(), decide(), decide_with(), make_filter(), factory(), msg(), reply_to(), test_ai_error_budget_and_disabled_in_mode_all() (+16 more)

### Community 66 - "conftest.py"
Cohesion: 0.09
Nodes (12): agent(), FakeAgent, FakeWeb, FakeZalo, make_bot(), factory(), web(), zalo() (+4 more)

### Community 67 - "Execution Steps"
Cohesion: 0.12
Nodes (15): 1. Initialize Convergence Context, 2. Load Artifacts (Progressive Disclosure), 3. Build the Intent Inventory, 4. Assess the Codebase and Classify Findings, 5. Assign Severity, 6. Present the In-Session Findings Summary, 7. Append Convergence Tasks (or report converged), 8. Provide Next Actions (Handoff) (+7 more)

### Community 68 - "test_google_login.py"
Cohesion: 0.11
Nodes (20): approve(), clean_env(), fake_google(), exchange(), id_token(), local(), make_client(), no_web() (+12 more)

### Community 69 - "web_reader.py"
Cohesion: 0.10
Nodes (14): brave_search(), configure(), extract_basic(), extract_main(), fetch_page(), FetchError, _read_page(), _read_youtube() (+6 more)

### Community 70 - "test_growth.py"
Cohesion: 0.12
Nodes (20): chat(), do(), ready(), judge(), talk(), test_a_better_version_is_kept_and_used_everywhere(), test_a_failed_review_loses_nothing(), test_a_long_mistake_book_is_merged_and_kept_in_the_archive() (+12 more)

### Community 71 - "test_personal.py"
Cohesion: 0.10
Nodes (13): ActivityStore, FakeApi, FakeMessage, test_add_tags_only_for_names_requested_with_tag_intent(), test_build_mentions_ignores_case_and_diacritics(), test_build_mentions_matches_known_names_longest_first(), test_listener_thread_dispatches_to_event_loop(), test_members_merge_group_list_and_recent_speakers() (+5 more)

### Community 72 - "Feature Specification: [FEATURE NAME]"
Cohesion: 0.15
Nodes (12): Assumptions, Edge Cases, Feature Specification: [FEATURE NAME], Functional Requirements, Key Entities *(include if feature involves data)*, Measurable Outcomes, Requirements *(mandatory)*, Success Criteria *(mandatory)* (+4 more)

### Community 76 - "now_ms"
Cohesion: 0.07
Nodes (10): now_ms(), now_vn(), JsonObjectFile, _ask_gemini(), register(), clear_room(), read_room(), write_room_settings() (+2 more)

### Community 77 - "Việc chủ VPS làm một lần (user `em` và `pylos` không tự làm được)"
Cohesion: 0.13
Nodes (13): Cấu hình `settings.env` (máy Windows và VPS), Lỗi thường gặp, Tạo OAuth client (một lần, ~10 phút), Đăng nhập trang quản lý PyloS bằng Google, 1. Service cho bot, 2. Cho user `pylos` điều khiển đúng 2 service (chọn MỘT cách), 3. Bật chế độ systemd cho bot trên VPS, 4. nginx (+5 more)

### Community 78 - "PromptBuilder"
Cohesion: 0.11
Nodes (10): _CachedFile, PromptBuilder, test_experience_comes_last_and_is_not_filter_instructions_alone(), test_prompt_builder_reads_workspace_and_strips_comments(), test_prompt_builder_without_files(), test_prompt_tells_model_the_sender_role(), build(), test_prompt_picks_up_a_new_file_and_falls_back_without_system() (+2 more)

### Community 80 - "test_documents.py"
Cohesion: 0.15
Nodes (9): ctx_for(), test_broken_docx_gives_a_readable_error(), test_chats_are_isolated_and_names_cannot_escape(), test_create_never_overwrites_and_supports_markdown(), test_create_read_edit_flow_queues_files_and_counts_limit(), test_limits_and_errors_do_not_queue_or_count(), test_tools_hidden_when_off(), tool() (+1 more)

### Community 82 - "test_assign_events.py"
Cohesion: 0.23
Nodes (12): basic(), calbot(), ctx(), test_assign_sends_people_and_source_and_reports_unlinked(), test_basic_can_only_assign_to_self(), test_basic_edits_only_own_events(), test_leader_assigns_to_team(), test_list_shows_who_has_it_in_their_app() (+4 more)

### Community 84 - "test_web_fixes.py"
Cohesion: 0.18
Nodes (14): oembed(), public_dns(), read(), serve(), test_blocked_site_gets_clear_message(), test_brave_search_errors(), test_brave_search_parses_results(), test_user_agent_carries_contact_only_when_set() (+6 more)

### Community 86 - "Ba vai trò: basic-user, leader, owner"
Cohesion: 0.40
Nodes (6): ASSIGN_ALLOWED / SCHEDULE_OWNER_ONLY, Giao lịch cho người trong nhóm (giao_lich, sua_lich, huy_lich), Lịch riêng của chủ web (them_lich_hen, xem_lich...), Ba vai trò: basic-user, leader, owner, Web bot lịch iforgotmywayhome (SCHEDULE_API_KEY), Lệnh trên Zalo (/allow, /mode, /team...)

### Community 87 - "Examples: times I should have stayed quiet"
Cohesion: 0.10
Nodes (19): 1. A human already answered, 2. Joining someone else's game, 3. Keyword, wrong meaning, 4. A reply turned into a task, 5. A group question answered first, 6. "m" was another person, 7. The person turned to someone else, Before you answer (+11 more)

### Community 88 - "test_web_fallback.py"
Cohesion: 0.08
Nodes (36): media_msg(), push(), SearchingAgent, test_download_failure_gets_notice(), test_followup_disabled_by_zero_turns(), test_followup_reattaches_recent_media_only(), test_group_caption_with_trigger_passes(), test_group_media_from_someone_else_after_call_is_ignored() (+28 more)

### Community 93 - "fence/SYSTEM.md"
Cohesion: 0.50
Nodes (3): Cách trả lời, Giới hạn, Vai trò

### Community 98 - "message_handler.py"
Cohesion: 0.11
Nodes (6): hut_file(), safe_name(), _norm(), Profile, looks_like_teaching(), strip_name_prefix()

### Community 99 - "speckit-plan/SKILL.md"
Cohesion: 0.18
Nodes (10): Completion Report, Done When, Key rules, Mandatory Post-Execution Hooks, Outline, Phase 0: Outline & Research, Phase 1: Design & Contracts, Phases (+2 more)

### Community 101 - "ImageAgent"
Cohesion: 0.21
Nodes (8): image_bot(), ImageAgent, ImageZalo, pictures(), test_generated_images_are_sent_before_the_text_and_counted(), test_image_send_failure_is_retried_dead_lettered_and_the_user_is_told(), test_replies_without_images_are_unchanged(), test_zalo_without_image_support_gets_a_clear_notice_without_retries()

### Community 103 - "test_central_clock.py"
Cohesion: 0.18
Nodes (16): after(), at(), test_a_failed_dream_is_tried_again_but_a_task_is_not(), test_a_restart_in_the_middle_of_a_job_does_not_repeat_it(), test_a_stuck_or_failing_agent_does_not_delay_another(), test_after_a_long_break_a_fresh_time_still_counts(), test_an_interrupted_or_failed_one_time_job_is_not_lost(), test_bad_times_are_refused() (+8 more)

### Community 105 - "settings_lookup"
Cohesion: 0.22
Nodes (4): env_lookup(), settings_lookup(), lookup(), test_settings_lookup_prefers_running_settings_then_environment()

### Community 107 - "SYSTEM.md"
Cohesion: 0.50
Nodes (3): Cách trả lời, Giới hạn, Vai trò

### Community 114 - "mention_tags.py"
Cohesion: 0.25
Nodes (8): add_tags(), build_mentions(), _find(), _fold_char(), fold_same_length(), _is_boundary(), _names(), utf16_len()

### Community 116 - ".login"
Cohesion: 0.17
Nodes (5): install_hook(), wrapped(), _import_zlapi(), _is_network_error(), test_network_errors_are_detected_through_zlapi_wrapping()

### Community 117 - "owner_commands.py"
Cohesion: 0.10
Nodes (16): describe_mode(), describe_model(), help_text(), parse_command(), parse_reply_command(), ParsedCommand, allows(), required_role() (+8 more)

### Community 118 - "4. Phần B — phần JavaScript/CSS chèn vào `graph.html`"
Cohesion: 0.22
Nodes (9): 4. Phần B — phần JavaScript/CSS chèn vào `graph.html`, B1. Màu và hình nút, B2. Đường nối: phân loại và màu, B3. Vòng toà, B4. Viền cộng đồng, B5. Bấm để làm sáng, B6. Nút chú thích góc trên bên trái, B7. Danh sách cộng đồng bên phải (của graphify) (+1 more)

### Community 122 - "instructions.py"
Cohesion: 0.11
Nodes (12): _fallbacks(), FilterInstructions, parse_profiles(), parse_tasks(), TaskModel, test_parse_profiles_table_and_defaults(), test_shipped_profile_table_is_valid_and_matches_defaults(), test_shipped_model_shift_has_the_image_task_and_still_all_profiles() (+4 more)

### Community 128 - "create_image.py"
Cohesion: 0.08
Nodes (13): DocLimit, ImageLimit, DailyCounter, configure(), _create(), ImageConfig, ready(), configure() (+5 more)

### Community 129 - "Cách dùng bot trên Zalo"
Cohesion: 0.14
Nodes (12): README (Bot trợ lý Zalo Gemini), Chạy trên acc Zalo cá nhân (zlapi, QR), Chế độ webhook, Zalo Bot Platform, Ba vai trò, Các file trong thư mục này, Cách dùng bot trên Zalo, Giao lịch cho người khác (web iforgotmywayhome) (+4 more)

### Community 134 - "ToolContext"
Cohesion: 0.17
Nodes (19): request(), _assign(), _cancel(), _event_fields(), _event_id(), _forget(), _is_own(), _list() (+11 more)

### Community 135 - "test_entrypoints.py"
Cohesion: 0.10
Nodes (11): folders(), test_every_zone_has_its_agreed_buildings(), test_four_zones_exactly(), test_lobby_dispatch_imports(), test_console_script_targets_exist(), test_every_module_imports(), test_every_top_level_package_is_bundled_into_the_exe(), test_exe_bundles_every_package_data_pattern_of_pylos() (+3 more)

### Community 145 - "speckit-specify/SKILL.md"
Cohesion: 0.18
Nodes (10): Completion Report, Done When, For AI Generation, Mandatory Post-Execution Hooks, Outline, Pre-Execution Checks, Quick Guidelines, Section Requirements (+2 more)

### Community 157 - "speckit-tasks/SKILL.md"
Cohesion: 0.18
Nodes (10): Checklist Format (REQUIRED), Completion Report, Done When, Mandatory Post-Execution Hooks, Outline, Phase Structure, Pre-Execution Checks, Task Generation Rules (+2 more)

### Community 158 - "Core Principles"
Cohesion: 0.18
Nodes (10): Core Principles, Governance, [PRINCIPLE_1_NAME], [PRINCIPLE_2_NAME], [PRINCIPLE_3_NAME], [PRINCIPLE_4_NAME], [PRINCIPLE_5_NAME], [PROJECT_NAME] Constitution (+2 more)

### Community 159 - "Core Principles"
Cohesion: 0.18
Nodes (10): Core Principles, Governance, [PRINCIPLE_1_NAME], [PRINCIPLE_2_NAME], [PRINCIPLE_3_NAME], [PRINCIPLE_4_NAME], [PRINCIPLE_5_NAME], [PROJECT_NAME] Constitution (+2 more)

### Community 160 - "message_filter.py"
Cohesion: 0.09
Nodes (21): addressees(), aliases(), _alternations(), _answered(), called_people(), describe(), _guessed_listener(), _is_reaction() (+13 more)

### Community 161 - "test_paths.py"
Cohesion: 0.18
Nodes (11): legacy_home(), old_chat_data(), test_chat_data_moves_into_one_hut_per_person_or_group(), test_city_migration_keeps_what_is_already_in_the_new_place(), test_hut_migration_keeps_a_hut_file_that_already_exists(), test_migrates_everything_to_userdata(), test_migrates_userdata_into_the_city_with_a_backup_and_drops_the_old_workspace(), test_restores_git_tracked_defaults() (+3 more)

### Community 162 - "Implementation Plan: [FEATURE]"
Cohesion: 0.22
Nodes (8): Complexity Tracking, Constitution Check, Documentation (this feature), Implementation Plan: [FEATURE], Project Structure, Source Code (repository root), Summary, Technical Context

### Community 163 - "writer.py"
Cohesion: 0.23
Nodes (8): add_markdown(), flush(), _cells(), _inline(), markdown_to_docx(), _rule(), _style(), _table()

### Community 164 - "test_regions_file.py"
Cohesion: 0.28
Nodes (4): B6. Phía PyloS, region_of(), test_every_file_under_a_building_lands_in_that_building(), test_tests_and_root_files_have_their_regions()

### Community 165 - "speckit-checklist/SKILL.md"
Cohesion: 0.25
Nodes (7): Anti-Examples: What NOT To Do, Checklist Purpose: "Unit Tests for English", Example Checklist Types & Sample Items, Execution Steps, Post-Execution Checks, Pre-Execution Checks, User Input

### Community 166 - "server_client.py"
Cohesion: 0.31
Nodes (5): base_url(), configured(), env_values(), server_config(), 7. Bảng lỗi chung có thể gặp (ngoài các bảng ở từng giai đoạn)

### Community 167 - "IncomingMessage"
Cohesion: 0.12
Nodes (4): IncomingMessage, CommandHandler, _pick_people(), test_pick_people_prefers_real_tags_and_skips_bot()

### Community 168 - "speckit-clarify/SKILL.md"
Cohesion: 0.29
Nodes (6): Completion Report, Done When, Mandatory Post-Execution Hooks, Outline, Pre-Execution Checks, User Input

### Community 170 - "speckit-implement/SKILL.md"
Cohesion: 0.29
Nodes (6): Completion Report, Done When, Mandatory Post-Execution Hooks, Outline, Pre-Execution Checks, User Input

### Community 171 - "speckit-constitution/SKILL.md"
Cohesion: 0.33
Nodes (5): Outline, Post-Execution Checks, Pre-Execution Checks, Scope Guard, User Input

### Community 172 - "Any"
Cohesion: 0.18
Nodes (9): around_quote(), batches(), build_explain_prompt(), build_prompt(), build_verify_prompt(), _line(), NothingToReview, suspects() (+1 more)

### Community 173 - "[CHECKLIST TYPE] Checklist: [FEATURE NAME]"
Cohesion: 0.40
Nodes (4): [Category 1], [Category 2], [CHECKLIST TYPE] Checklist: [FEATURE NAME], Notes

### Community 174 - "Model keys"
Cohesion: 0.50
Nodes (3): cloudflare-main, gemini-main, Model keys

### Community 175 - "test_model_calls.py"
Cohesion: 0.31
Nodes (8): catalog(), test_bad_entries_are_skipped_with_a_warning_and_never_print_secrets(), test_catalog_reloads_when_the_file_changes(), test_entries_for_the_admin_page_hold_no_secret_values(), test_gemini_provider_keeps_one_client_per_key_and_renews_it_when_the_key_changes(), test_key_with_unset_variable_is_unusable_and_warns_once(), test_model_in_two_keys_uses_the_first(), test_resolve_gives_key_provider_and_extra_variables()

### Community 177 - "files.py"
Cohesion: 0.14
Nodes (11): fetch_document(), clean_name(), DocInfo, docs_dir(), folder_size(), list_docs(), prune(), resolve() (+3 more)

### Community 178 - "check_secrets.py"
Cohesion: 0.43
Nodes (4): check_dir(), check_exe(), main(), secrets_from_env()

### Community 179 - "test_zalo_qr_login_saves_session_and_enables_personal"
Cohesion: 0.50
Nodes (3): test_zalo_qr_login_saves_session_and_enables_personal(), report(), run()

### Community 180 - "test_personal_media.py"
Cohesion: 0.36
Nodes (7): make(), test_link_card_becomes_text(), test_media_without_url_is_not_media(), test_photo_keeps_url_and_caption(), test_sticker_file_and_unknown_are_not_media(), test_text_unchanged(), test_voice_and_video()

### Community 181 - "AgentRegistry"
Cohesion: 0.08
Nodes (21): AgentRegistry, default_soul(), _line(), _parse(), RegistryError, slug(), _strings(), _tokens() (+13 more)

### Community 182 - "admin_web_server.py"
Cohesion: 0.06
Nodes (19): load_session(), make_imei(), create_app(), webhook(), _bool(), ConfigError, _csv(), _int() (+11 more)

### Community 183 - "5. Phần C — kiểm thử"
Cohesion: 0.33
Nodes (5): 5. Phần C — kiểm thử, C1. Test tự động (`tests/lobby/atlas/test_region_map.py`, thêm), C2. Kiểm tra bằng mắt (mở `graphify-out/graph.html`), C3. Hiệu năng, groups()

### Community 184 - "PyloS — rules for Claude Code"
Cohesion: 0.29
Nodes (6): Conventions, Finding things: one map, graphify, Hard rules, PyloS — rules for Claude Code, Tests

### Community 185 - "filter.py"
Cohesion: 0.24
Nodes (3): BotContext, detect_category(), ensure_correct_model()

### Community 186 - "test_chat_room.py"
Cohesion: 0.09
Nodes (37): agent(), owner(), RoomAgent, said(), test_a_file_error_never_leaves_an_agent_stuck_speaking(), test_a_message_cleared_while_an_agent_types_is_not_answered(), test_a_model_error_rests_each_agent_instead_of_hammering(), test_a_quiet_room_costs_nothing() (+29 more)

### Community 189 - "test_tavily.py"
Cohesion: 0.23
Nodes (6): fresh_config(), serve(), test_tavily_errors(), test_tavily_network_error(), test_tavily_sends_bearer_key_and_parses_results(), test_tavily_without_answer_has_no_answer_key()

### Community 190 - "Any"
Cohesion: 0.10
Nodes (7): ActiveModelStore, _clean_map(), _clean_teams(), UsageStore, test_usage_store_rolls_over_by_day(), test_usage_store_shared_between_processes(), test_group_model_mode_and_held_model_are_exposed()

### Community 192 - "test_bot_split.py"
Cohesion: 0.36
Nodes (6): send(), test_failed_part_stops_and_keeps_the_rest(), flaky(), test_multiline_reply_goes_as_separate_messages(), test_reply_split_off_sends_one_message(), test_two_sends_to_one_chat_do_not_interleave()

### Community 193 - "ScheduleBook"
Cohesion: 0.23
Nodes (6): default_jobs(), Job, _parse(), ScheduleBook, ScheduleError, test_schedule_book_limits_and_ownership()

### Community 194 - "chat_room.py"
Cohesion: 0.33
Nodes (3): lines(), Plan, RoomCoordinator

### Community 195 - "ChatRoom"
Cohesion: 0.08
Nodes (6): to_plain_text(), call_kind(), trace_message(), ChatRoom, PendingTurn, RoomSettings

### Community 196 - "personal_account.py"
Cohesion: 0.20
Nodes (10): Quote, _as_dict(), attachment_of(), _log_failure(), _mention_ids(), _mention_list(), mention_names(), quote_of() (+2 more)

### Community 197 - "test_send_image.py"
Cohesion: 0.17
Nodes (9): image_size(), ThreadType, ImageApi, jpeg(), png(), test_image_size_reads_png_and_jpeg_headers(), test_personal_send_image_unknown_format_and_errors(), test_personal_send_image_uses_real_size_caption_and_chat_type() (+1 more)

### Community 198 - "test_self_review.py"
Cohesion: 0.15
Nodes (17): reviewer(), row(), say(), test_adapt_reads_every_new_message_in_batches_and_waits_for_budget(), test_adapt_runs_silently_on_schedule_and_reads_only_new_messages(), test_command_after_bot_tag_is_recognised(), test_errors_that_do_not_match_the_chat_are_dropped(), test_evaluate_filter_uses_decisions_and_own_workspace() (+9 more)

### Community 199 - "glossary_terms.py"
Cohesion: 0.36
Nodes (4): configure(), _from_message(), _remember(), _words()

### Community 200 - "RoomStore"
Cohesion: 0.19
Nodes (4): _day(), RoomStore, test_store_reads_across_days_in_order(), test_store_reads_only_new_whole_lines()

### Community 201 - "Kế hoạch: Server Bot Zalo chạy Agent (AI)"
Cohesion: 0.11
Nodes (18): 0. Quyết định đã chốt, 10. Tiến độ, 1. Chọn kênh Zalo, 1a. Zalo Bot Platform: các sự kiện đã xác minh, 2. Kiến trúc, 3. Công nghệ, 3a. Nhận tin khi chạy local, chưa có domain, 3b. Chạy 24/7 khi chưa có VPS (+10 more)

### Community 202 - "message_handler.py"
Cohesion: 0.16
Nodes (17): fetch_attachment(), Limits, MediaError, MediaFile, pick_mime(), sniff_mime(), Attachment, make_file() (+9 more)

### Community 203 - "Giao diện quản lý web (127.0.0.1:8081)"
Cohesion: 0.20
Nodes (10): Giao diện quản lý web (127.0.0.1:8081), Tool tự viết (custom_tools), Gemini agent, Đăng nhập Google trang quản lý (ADMIN_EMAIL), Memorydata và Session, Bộ lọc tin nhóm, settings.env, userdata (config, data, system) (+2 more)

### Community 204 - "_gemini"
Cohesion: 0.40
Nodes (5): _Ok, test_classify_drops_thinking_when_model_rejects_it(), generate_content(), test_classify_retries_once_on_timeout_then_reports_clearly(), generate_content()

### Community 205 - "test_agents_api.py"
Cohesion: 0.11
Nodes (9): client(), env_path(), test_a_private_key_goes_in_but_never_comes_out(), test_bad_requests(), test_growth_and_memory_belong_to_the_owner_too(), test_private_tasks_follow_the_history_switch(), test_schedule_over_the_api(), test_the_room_has_a_name_on_the_trace_page() (+1 more)

### Community 206 - "dream.py"
Cohesion: 0.18
Nodes (12): scrub(), scrub_block(), arrange(), ids(), settle(), build(), _dicts(), _numbers() (+4 more)

### Community 207 - "AdminSessions"
Cohesion: 0.29
Nodes (4): 3. PyloS, P2. Đăng nhập Google riêng của PyloS, P3. Giao diện PyloS: vàng sáng + đen khối, AdminSessions

### Community 208 - "trace_chat"
Cohesion: 0.12
Nodes (19): is_trace_path(), read_day(), read_system(), trace_chat(), trace_day(), trace_days_of(), trace_name(), _private_name() (+11 more)

### Community 209 - "12. Kế hoạch: file .exe mở giao diện quản lý bot (Windows)"
Cohesion: 0.17
Nodes (12): 12.10 Cần bạn xác nhận trước khi làm, 12.11 Tiến độ (2026-10-22), 12.1 Mục tiêu, 12.2 Chọn cách làm, 12.3 Kiến trúc, 12.4 Biểu tượng khay (system tray), 12.5 Những chỗ trong code hiện tại phải sửa để đóng gói được, 12.6 Đóng gói (+4 more)

### Community 210 - "SelfReviewer"
Cohesion: 0.22
Nodes (3): add_errors(), read_experience(), SelfReviewer

### Community 211 - "tray_icon.py"
Cohesion: 0.08
Nodes (10): make_icon(), write_ico(), Tray, command(), is_enabled(), migrate(), set_enabled(), _registry_autostart() (+2 more)

### Community 212 - "test_filter_apartment.py"
Cohesion: 0.36
Nodes (6): ask(), CapturingAgent, msg(), test_filter_uses_apartment_instructions_else_default(), test_reads_every_doc_skips_hidden_and_comments(), test_single_doc_is_used_as_is_and_missing_workspace_is_empty()

### Community 213 - ".ask"
Cohesion: 0.16
Nodes (5): call(), load(), test_ask_refuses_unknown_loops_and_too_deep(), test_ask_times_out_and_reports_errors(), test_asking_a_resting_agent_says_so()

### Community 214 - "cron_time.py"
Cohesion: 0.18
Nodes (5): CronError, CronTime, _field(), parse(), _schedule()

### Community 215 - "agentLife"
Cohesion: 0.25
Nodes (17): actionButton(), agentLife(), drawGrowth(), drawKeys(), drawMemory(), drawSchedule(), jobForm(), jobRow() (+9 more)

### Community 218 - "COORDINATOR.md"
Cohesion: 0.40
Nodes (4): Output (strict), TASK: called, TASK: owner, TASK: small_talk

### Community 219 - "experiment.py"
Cohesion: 0.15
Nodes (9): build_judging(), build_proposal(), decide(), parse_judging(), parse_proposal(), parse_replies(), pick_situations(), situations_text() (+1 more)

### Community 220 - "ZaloError"
Cohesion: 0.11
Nodes (5): ZaloError, ZaloUnsupported, _decoded(), FileDoneWatcher, send_file()

### Community 221 - "Khoa"
Cohesion: 0.50
Nodes (3): How I talk, How I work, Khoa

### Community 222 - "Mira"
Cohesion: 0.50
Nodes (3): How I talk, How I work, Mira

### Community 223 - "reflection.py"
Cohesion: 0.25
Nodes (9): build(), _grams(), measure(), _own_line(), parse(), parse_scores(), score(), similarity() (+1 more)

### Community 224 - "register"
Cohesion: 0.29
Nodes (15): register(), add_job(), book(), check_key(), delete_job(), find(), forget_item(), home() (+7 more)

### Community 226 - "clip_words"
Cohesion: 0.17
Nodes (9): clip_words(), Candidate, check_errors(), confirmed(), _number(), _one_line(), parse_errors(), verbatim_entry() (+1 more)

### Community 231 - "editor.py"
Cohesion: 0.32
Nodes (8): append_markdown(), backup(), _open(), overwrite_markdown(), _paragraphs(), _replace_in_paragraph(), replace_text(), restore()

### Community 232 - "self_tools.py"
Cohesion: 0.31
Nodes (8): note_tool(), run(), _params(), post_tool(), schedule_tool(), run(), show(), remember()

### Community 234 - "Brain"
Cohesion: 0.22
Nodes (4): agent(), Brain, life(), answer()

### Community 237 - "_client"
Cohesion: 0.33
Nodes (3): _client(), test_client_builds_url_and_returns_result(), test_client_raises_on_not_ok_and_hides_token()

### Community 238 - "request_path"
Cohesion: 0.40
Nodes (3): request_path(), test_the_owner_can_run_a_job_now(), test_background_work_leaves_quota_for_talking()

### Community 239 - "line_problem"
Cohesion: 0.50
Nodes (3): line_problem(), test_growth_cannot_touch_rules(), test_real_character_lines_are_accepted()

## Knowledge Gaps
- **10 isolated node(s):** `zalo-assistant-bot`, `gateway (bot chạy nền)`, `Chạy 24/7 bằng Task Scheduler`, `Chạy trên acc Zalo cá nhân (zlapi, QR)`, `Chế độ webhook` (+5 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1454 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **80 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `now_ms()` connect `now_ms` to `JsonLinesFile`, `event`, `InstanceLock`, `ToolContext`, `Settings`, `test_desktop.py`, `HistoryStore`, `qr_login.py`, `AgentKeys`, `create_app`, `Apartment`, `Settings`, `test_media_fetch.py`, `test_conversation.py`, `test_documents_flow.py`, `PersonalZalo`, `IncomingMessage`, `GroupStore`, `ZaloClient`, `command_line.py`, `AgentProfile`, `run_polling`, `MemoryDataStore`, `admin_web_server.py`, `Any`, `call_trace.py`, `incoming_message.py`, `test_filter.py`, `personal_account.py`, `test_self_review.py`, `RoomStore`, `message_handler.py`, `test_filter_apartment.py`, `cron_time.py`, `test_web_fallback.py`, `register`, `message_handler.py`, `ReviewState`, `owner_commands.py`?**
  _High betweenness centrality (0.071) - this node is a cross-community bridge._
- **Are the 96 inferred relationships involving `Settings` (e.g. with `_admin()` and `_build_agent()`) actually correct?**
  _`Settings` has 96 INFERRED edges - model-reasoned connections that need verification._
- **What connects `zalo-assistant-bot`, `gateway (bot chạy nền)`, `Chạy 24/7 bằng Task Scheduler` to the rest of the system?**
  _10 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `JsonLinesFile` be split into smaller, more focused modules?**
  _Cohesion score 0.08866995073891626 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `JsonLinesFile`, `handover_job.py`, `schedule_web.py`, `Settings`, `split_message`, `HistoryStore`, `qr_login.py`, `Desktop`, `AgentKeys`, `agent_tools/__init__.py`, `Settings`, `LongTermMemory`, `gemini_agent.py`, `auto_update.py`, `test_agent.py`, `AdminContext`, `google_login.py`, `ZaloClient`, `AdminDevices`, `command_line.py`, `GeminiAgent`, `AgentRegistry`, `admin_web_server.py`, `KeyEntry`, `MemoryDataStore`, `test_handover.py`, `test_vps_supervisor.py`, `os`, `test_google_login.py`, `now_ms`, `test_agents_api.py`, `PromptBuilder`, `AdminSessions`, `trace_chat`, `register`, `message_handler.py`, `settings_lookup`?**
  _High betweenness centrality (0.066) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `create_app()` (e.g. with `ConfigError` and `Settings`) actually correct?**
  _`create_app()` has 15 INFERRED edges - model-reasoned connections that need verification._
- **Should `handover_job.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06790890269151138 - nodes in this community are weakly interconnected._