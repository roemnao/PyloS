# Graph Report - pylosSever  (2026-12-03)

## Corpus Check
- 243 files · ~171,913 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 20 file(s) not represented in the graph (top: .woff2 9, (none) 5, .css 2)

## Summary
- 3049 nodes · 7120 edges · 209 communities (135 shown, 74 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 774 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `0343eddf`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- JsonLinesFile
- handover_job.py
- handover.py
- event
- test_admin.py
- InstanceLock
- DocError
- IncomingMessage
- pathlib
- split_message
- test_desktop.py
- Envelope
- JsonObjectFile
- qr_login.py
- os
- Desktop
- catalog.py
- ._say
- admin_page.js
- create_app
- agent_tools/__init__.py
- test_personal.py
- Settings
- steps
- 4. Các bước
- test_media_fetch.py
- common.ps1
- pytest
- mention_tags.py
- test_send_file.py
- personal_account.py
- test_documents_flow.py
- PersonalZalo
- Đưa bản đồ vùng vào thẳng graphify — kế hoạch chi tiết
- Tasks: [FEATURE NAME]
- check_url
- Bản đồ vùng — hướng dẫn sửa lại cho dễ đọc
- 3. Phần A — sửa code Python (`region_map.py`)
- speckit-analyze/SKILL.md
- auto_update.py
- GroupStore
- test_web_reader.py
- config.py
- test_agent.py
- re
- Turn
- AdminContext
- .reply
- Kế hoạch: Server Bot Zalo chạy Agent (AI)
- GeminiAgent
- MemoryDataStore
- push
- message_handler.py
- test_config_client_webhook.py
- Bot
- cloudflare.py
- httpx
- steps
- test_handover.py
- test_vps_supervisor.py
- Natural chat as Lila
- reader.py
- google_login.py
- instructions.py
- tray_icon.py
- ToolContext
- conftest.py
- Execution Steps
- test_google_login.py
- test_documents.py
- PromptBuilder
- test_filter.py
- Feature Specification: [FEATURE NAME]
- command_line.py
- Cách dùng bot trên Zalo
- Real mistakes
- editor.py
- test_assign_events.py
- test_web_fixes.py
- Ba vai trò: basic-user, leader, owner
- cloudflare.py
- fence/SYSTEM.md
- remote_server.py
- web_reader.py
- speckit-plan/SKILL.md
- ImageAgent
- HistoryStore
- gateway (bot chạy nền)
- ModelCalls
- SYSTEM.md
- zalo-assistant-bot
- test_send_image.py
- test_transient_errors_are_retried_but_others_are_not
- shutil
- 4. Phần B — phần JavaScript/CSS chèn vào `graph.html`
- instructions.py
- DailyCounter
- model_calls/__init__.py
- assign_events.py
- documents.py
- speckit-specify/SKILL.md
- speckit-tasks/SKILL.md
- Core Principles
- Core Principles
- send_file
- json
- Implementation Plan: [FEATURE]
- 11. Kế hoạch: giao diện quản lý bot (web dashboard)
- test_regions_file.py
- speckit-checklist/SKILL.md
- _zalo_login
- .handle
- speckit-clarify/SKILL.md
- speckit-implement/SKILL.md
- speckit-constitution/SKILL.md
- test_entrypoints.py
- [CHECKLIST TYPE] Checklist: [FEATURE NAME]
- Model keys
- test_model_calls.py
- AdminDevices
- userdata_paths.py
- qr_login.py
- ZaloClient
- 12. Kế hoạch: file .exe mở giao diện quản lý bot (Windows)
- server_client.py
- create_app
- 5. Phần C — kiểm thử
- FailedStore
- rollback
- AdminSessions
- Model shift: which kind of work is this, and which model runs it?
- test_zalo_qr_login_saves_session_and_enables_personal
- test_tavily.py
- _fails_over
- test_bot_split.py
- test_memorydata.py
- FakeModels
- ActiveModelStore
- owner_commands.py
- RateLimiter
- run_polling
- cdn
- failed_action
- strip_fake_notes
- test_polling_delivers_updates_and_survives_errors
- .login

## God Nodes (most connected - your core abstractions)
1. `Settings` - 104 edges
2. `create_app()` - 92 edges
3. `event()` - 86 edges
4. `ToolContext` - 60 edges
5. `Bot` - 53 edges
6. `send()` - 53 edges
7. `now_ms()` - 52 edges
8. `Turn` - 39 edges
9. `Desktop` - 37 edges
10. `IncomingMessage` - 37 edges

## Surprising Connections (you probably didn't know these)
- `4b. Lưu trữ `.txt` và workspace `.md`` --references--> `seen()`  [INFERRED]
  src/pylos/management/managers/plans/PLAN.md → tests/management/owner/test_remote_proxy.py
- `W2. Dữ liệu riêng cho từng người (nền cho Lịch / Công việc / Đề xuất / Nguồn trên web người dùng)` --references--> `web()`  [INFERRED]
  src/pylos/management/managers/plans/KE-HOACH-CAP-NHAT-2026-11-01.md → tests/conftest.py
- `B6. Phía PyloS` --references--> `region_of()`  [INFERRED]
  src/pylos/management/owner/private_plans/graphify_regions_plan.md → tests/lobby/atlas/test_regions_file.py
- `W1. Một kiểu đăng nhập (Gmail) + phân quyền Owner / Technician / User + gộp về một tên miền` --references--> `role()`  [INFERRED]
  src/pylos/management/managers/plans/KE-HOACH-CAP-NHAT-2026-11-01.md → tests/lobby/dispatch/test_roles.py
- `Hard rules` --references--> `migrate_to_city()`  [INFERRED]
  CLAUDE.md → src/pylos/lobby/dispatch/shared/userdata_paths.py

## Import Cycles
- None detected.

## Communities (209 total, 74 thin omitted)

### Community 0 - "JsonLinesFile"
Cohesion: 0.14
Nodes (11): SeenStore, JsonLinesFile, test_group_leaders_persist_and_old_records_load(), test_group_store_seed_and_persist(), test_group_teams_and_leader_added_by(), test_jsonl_append_rewrite_and_utf8(), test_jsonl_skips_broken_lines(), test_lone_surrogate_does_not_crash_write() (+3 more)

### Community 1 - "handover_job.py"
Cohesion: 0.12
Nodes (24): set_standby(), _bundle_path(), current(), Job, JobError, precheck(), _rollback_local(), work() (+16 more)

### Community 2 - "handover.py"
Cohesion: 0.18
Nodes (12): backup_dir(), export_bundle(), HandoverError, import_bundle(), _prune_backups(), read_manifest(), _skip(), _sources() (+4 more)

### Community 3 - "event"
Cohesion: 0.10
Nodes (53): event(), send(), shift_bot(), test_agent_error_sends_apology(), test_allow_all_chats_answers_everywhere_but_deny_still_blocks(), test_allow_all_off_by_default(), test_apply_settings_passes_new_keys_to_the_agents_model_calls(), test_assign_allowed_all_still_opens_everyone() (+45 more)

### Community 4 - "test_admin.py"
Cohesion: 0.07
Nodes (10): client(), env_path(), test_bot_control_uses_gateway(), test_group_changes_reach_running_bot_without_clobbering(), test_groups_list_shows_leaders(), test_page_and_every_asset_it_links_are_served(), test_public_url_host_allowed_behind_nginx(), test_rejects_foreign_host() (+2 more)

### Community 5 - "InstanceLock"
Cohesion: 0.06
Nodes (38): Conventions, Finding things: one map, graphify, Hard rules, PyloS — rules for Claude Code, Tests, gui_running(), InstanceLock (+30 more)

### Community 6 - "DocError"
Cohesion: 0.12
Nodes (19): fetch_document(), _check(), _create(), _edit(), _folder(), _list(), _read(), clean_name() (+11 more)

### Community 7 - "IncomingMessage"
Cohesion: 0.15
Nodes (3): Decision, MessageFilter, IncomingMessage

### Community 8 - "pathlib"
Cohesion: 0.12
Nodes (3): AlreadyRunning, ensure_admin_token(), FieldSpec

### Community 9 - "split_message"
Cohesion: 0.13
Nodes (18): _blocks(), _max_prefix(), _merge(), split_message(), split_reply(), to_plain_text(), utf16_len(), test_code_block_and_list_stay_together() (+10 more)

### Community 10 - "test_desktop.py"
Cohesion: 0.07
Nodes (11): _free_port(), test_autostart_registry_roundtrip(), test_desktop_bot_actions_report_to_tray(), test_ensure_admin_token_writes_once(), test_env_template_keeps_data_inside_the_city(), test_free_port_skips_busy_port(), test_frozen_child_gets_its_own_unpack_dir(), test_gateway_stops_bot_gracefully_with_flag() (+3 more)

### Community 11 - "Envelope"
Cohesion: 0.07
Nodes (18): Bus, InProcessBus, Envelope, EnvelopeLog, test_delivers_to_sync_and_async_handlers(), a(), test_failing_handler_does_not_block_others(), test_log_has_metadata_but_never_the_payload() (+10 more)

### Community 12 - "JsonObjectFile"
Cohesion: 0.09
Nodes (11): ready(), ready(), today_vn(), StateStore, StatsStore, UsageStore, JsonObjectFile, test_stats_activity_and_failed_stores() (+3 more)

### Community 13 - "qr_login.py"
Cohesion: 0.13
Nodes (8): Cancelled, QrLogin, QrLoginError, QrStatus, FakeResponse, FakeZalo, test_cancel_stops_before_next_request(), test_declined_and_expired()

### Community 14 - "os"
Cohesion: 0.20
Nodes (9): code_version(), collect(), _git(), last_update_run(), _latest_remote(), _memory(), _systemd_state(), _uptime_seconds() (+1 more)

### Community 15 - "Desktop"
Cohesion: 0.12
Nodes (6): Desktop, watch(), work(), work(), update_flag_file(), run()

### Community 16 - "catalog.py"
Cohesion: 0.18
Nodes (6): ModelCatalog, parse_keys(), _Raw, _split(), test_missing_file_means_every_model_uses_the_default_key(), test_shipped_model_keys_file_parses_and_lists_the_image_models()

### Community 18 - "admin_page.js"
Cohesion: 0.06
Nodes (92): 0. Mốc ban đầu (đã kiểm tra ngày 01/11/2026), 1.1 PyloS đang phụ thuộc web ở những chỗ không liên quan tới giao lịch, 1.2 Web có hai tên miền và hai kiểu tài khoản, 1.3 Vì sao đồng bộ Google Lịch "mỗi giờ phải bấm lại, một lúc lại out", 1. Hiện trạng: những chỗ đang dính nhau và đang lỗi, 2. Quyết định đã chốt (hỏi lại người yêu cầu ngày 01/11/2026), 4. Web (quanlythoigian), 5. Thứ tự đưa lên production (+84 more)

### Community 19 - "create_app"
Cohesion: 0.09
Nodes (34): create_app(), auth_options(), _base_url(), config_error(), devices(), google_begin(), google_callback(), google_poll() (+26 more)

### Community 20 - "agent_tools/__init__.py"
Cohesion: 0.11
Nodes (15): discover(), _load_external(), Tool, ToolRegistry, tools(), test_gemini_classify_requests_json_and_counts_tokens(), test_external_tools_are_loaded_and_broken_ones_skipped(), test_tools_hidden_when_disabled() (+7 more)

### Community 21 - "test_personal.py"
Cohesion: 0.16
Nodes (12): ActivityStore, FakeApi, FakeMessage, make_personal(), test_listener_thread_dispatches_to_event_loop(), test_members_merge_group_list_and_recent_speakers(), test_names_learned_from_incoming_tags(), test_send_error_becomes_zalo_error() (+4 more)

### Community 22 - "Settings"
Cohesion: 0.09
Nodes (38): _admin(), _update(), clear_pid(), clear_standby(), _end_task(), follow_log(), is_running(), _kill() (+30 more)

### Community 23 - "steps"
Cohesion: 0.06
Nodes (30): args, inputs, integration, spec, default, prompt, type, any (+22 more)

### Community 24 - "4. Các bước"
Cohesion: 0.15
Nodes (13): 4. Các bước, B0. Sao lưu và chốt phiên bản, B10. Kiểm bằng mắt, B11. Khi nâng cấp graphify, B12. Hoàn tất, B1. Tạo thư mục nguồn `SRC`, B2. Chuyển code từ `region_map.py` sang `SRC\regions\` (giữ nguyên hành vi), B3. Ba cách chia vùng (`zoning.py`) (+5 more)

### Community 25 - "test_media_fetch.py"
Cohesion: 0.08
Nodes (31): fetch_attachment(), Limits, MediaError, MediaFile, pick_mime(), sniff_mime(), MediaStore, _read_rows() (+23 more)

### Community 26 - "common.ps1"
Cohesion: 0.16
Nodes (19): Find-SpecifyRoot(), Format-SpecKitCommand(), Get-CurrentBranch(), Get-FeaturePathsEnv(), Get-InvokeSeparator(), Get-NormalizedPriority(), Get-Python3Command(), Get-RepoRoot() (+11 more)

### Community 27 - "pytest"
Cohesion: 0.17
Nodes (14): AccessDenied, Actor, check_access(), _inside(), city(), ok(), test_case_tricks_do_not_work_on_windows(), test_closed_places_are_refused_for_bots() (+6 more)

### Community 28 - "mention_tags.py"
Cohesion: 0.18
Nodes (11): add_tags(), build_mentions(), _find(), _fold_char(), fold_same_length(), _is_boundary(), _names(), utf16_len() (+3 more)

### Community 29 - "test_send_file.py"
Cohesion: 0.10
Nodes (10): clean_watcher(), doc(), done(), FileApi, Resp, test_file_done_arriving_during_the_wait_is_picked_up(), test_no_file_done_means_unsupported_so_the_bot_falls_back_to_text(), test_private_chat_uploads_waits_for_file_done_then_sends() (+2 more)

### Community 30 - "personal_account.py"
Cohesion: 0.25
Nodes (8): _as_dict(), attachment_of(), _log_failure(), _mention_ids(), _mention_list(), mention_names(), to_incoming(), _to_int()

### Community 31 - "test_documents_flow.py"
Cohesion: 0.15
Nodes (17): docs(), DocZalo, FakingAgent, file_msg(), make(), NoFileZalo, push(), RecordingAgent (+9 more)

### Community 32 - "PersonalZalo"
Cohesion: 0.12
Nodes (5): PersonalZalo, send(), send(), path(), tail()

### Community 33 - "Đưa bản đồ vùng vào thẳng graphify — kế hoạch chi tiết"
Cohesion: 0.22
Nodes (7): 0. Kết quả cần đạt, 1. Hiện trạng đã kiểm (không cần dò lại), 2. Kiến trúc sau khi sửa, 3. Định dạng chung: file phân vùng (`regions.json`), 5. Lỗi có thể xảy ra, 6. Thứ tự làm và điều kiện xong, Đưa bản đồ vùng vào thẳng graphify — kế hoạch chi tiết

### Community 34 - "Tasks: [FEATURE NAME]"
Cohesion: 0.07
Nodes (26): Dependencies & Execution Order, Format: `[ID] [P?] [Story] Description`, Implementation for User Story 1, Implementation for User Story 2, Implementation for User Story 3, Implementation Strategy, Incremental Delivery, MVP First (User Story 1 Only) (+18 more)

### Community 35 - "check_url"
Cohesion: 0.12
Nodes (6): check_url(), _forbidden(), fake_dns(), test_internal_or_odd_urls_are_blocked(), test_public_urls_are_allowed(), test_unresolvable_host_is_reported()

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
Cohesion: 0.18
Nodes (13): _mark_good(), _find_uv(), _git(), install_libs(), mark_good(), pending_commits(), python_for_pip(), resume() (+5 more)

### Community 40 - "GroupStore"
Cohesion: 0.17
Nodes (4): GroupState, GroupStore, change(), _mtime()

### Community 41 - "test_web_reader.py"
Cohesion: 0.13
Nodes (24): html_response(), public_dns(), read(), search_call(), serve(), test_disabled_tool_cannot_be_called(), test_http_error_is_reported(), test_huge_page_is_cut_not_loaded_whole() (+16 more)

### Community 42 - "config.py"
Cohesion: 0.18
Nodes (10): _bool(), ConfigError, _csv(), _int(), Settings, 13. Điều khiển bot trên VPS từ ứng dụng ở máy này, test_defaults_and_validation(), test_missing_secrets_are_listed() (+2 more)

### Community 43 - "test_agent.py"
Cohesion: 0.30
Nodes (18): api_error(), chain_agent(), keyed_agent(), PerModel, response(), test_classify_uses_fallback_models(), test_each_model_is_called_with_the_client_of_its_own_key(), test_empty_reply_falls_back() (+10 more)

### Community 44 - "re"
Cohesion: 0.12
Nodes (7): is_chatter(), BotContext, detect_category(), ensure_correct_model(), strip_name_prefix(), test_bot_never_calls_web_on_plain_message(), test_server_client_paths_are_only_scheduling_paths()

### Community 45 - "Turn"
Cohesion: 0.26
Nodes (13): Turn, FakeFiles, make(), media_file(), test_expired_file_uri_uploads_again(), test_inline_budget_is_shared_across_turns(), test_large_photo_is_uploaded(), test_small_photo_is_inlined() (+5 more)

### Community 46 - "AdminContext"
Cohesion: 0.14
Nodes (5): client(), seen(), test_http_remote_url_is_refused(), test_not_configured(), test_proxy_blocks_sensitive_paths()

### Community 47 - ".reply"
Cohesion: 0.14
Nodes (4): Agent, AgentReply, done(), slow_reply()

### Community 48 - "Kế hoạch: Server Bot Zalo chạy Agent (AI)"
Cohesion: 0.12
Nodes (16): 0. Quyết định đã chốt, 10. Tiến độ, 1. Chọn kênh Zalo, 1a. Zalo Bot Platform: các sự kiện đã xác minh, 2. Kiến trúc, 3. Công nghệ, 3a. Nhận tin khi chạy local, chưa có domain, 3b. Chạy 24/7 khi chưa có VPS (+8 more)

### Community 49 - "GeminiAgent"
Cohesion: 0.14
Nodes (4): GeminiAgent, _usage_tokens(), test_search_without_grounding_metadata(), test_a_client_given_directly_ignores_the_key_book()

### Community 50 - "MemoryDataStore"
Cohesion: 0.16
Nodes (5): _clean_map(), _clean_teams(), MemoryDataStore, memorydata(), test_memorydata_api_shows_filter_result_and_respects_history_switch()

### Community 51 - "push"
Cohesion: 0.07
Nodes (39): cdn(), media_msg(), push(), SearchingAgent, test_download_failure_gets_notice(), test_followup_disabled_by_zero_turns(), test_followup_reattaches_recent_media_only(), test_group_caption_with_trigger_passes() (+31 more)

### Community 52 - "message_handler.py"
Cohesion: 0.08
Nodes (6): now_vn(), _current_time(), OutgoingImage, EchoAgent, MediaRef, ToolStep

### Community 53 - "test_config_client_webhook.py"
Cohesion: 0.15
Nodes (5): RedactFilter, _client(), test_client_builds_url_and_returns_result(), test_client_raises_on_not_ok_and_hides_token(), test_redact_filter_hides_secrets()

### Community 54 - "Bot"
Cohesion: 0.09
Nodes (4): Bot, run(), Job, test_tagging_personal_account_answers_and_strips_tag()

### Community 55 - "cloudflare.py"
Cohesion: 0.18
Nodes (3): _describe(), ModelCallError, sniff_image_mime()

### Community 56 - "httpx"
Cohesion: 0.17
Nodes (16): ctx_for(), FakeCalls, ok_json(), provider(), test_cloudflare_accepts_a_raw_image_response(), test_cloudflare_errors_are_clear_and_never_leak_the_token(), test_cloudflare_nsfw_false_positive_asks_the_model_to_rephrase(), test_cloudflare_sends_prompt_steps_and_token_and_decodes_base64() (+8 more)

### Community 57 - "steps"
Cohesion: 0.13
Nodes (14): jobs, test, name, on, pull_request, push, branches, run (+6 more)

### Community 58 - "test_handover.py"
Cohesion: 0.10
Nodes (18): AdminContext, clean_env(), make_side(), pair(), run_job(), running(), test_export_endpoint_returns_zip(), test_export_import_roundtrip_and_exclusions() (+10 more)

### Community 59 - "test_vps_supervisor.py"
Cohesion: 0.24
Nodes (10): make_settings(), test_api_server_returns_info_without_secrets(), test_collect_skips_systemd_on_non_systemd(), test_run_command_exits_in_standby(), test_standby_blocks_start_until_forced(), test_supervisor_value_is_validated(), test_systemctl_falls_back_to_sudo(), test_systemd_failure_is_reported() (+2 more)

### Community 60 - "Natural chat as Lila"
Cohesion: 0.17
Nodes (11): Habits, Humor, Layout of each reply, Natural chat as Lila, Nox, Patterns (from Vietnamese news-site comments, Nov 2026), Real examples from this person (read these first), Rules (+3 more)

### Community 61 - "reader.py"
Cohesion: 0.21
Nodes (8): _cell(), docx_to_markdown(), _is_item(), _paragraph_md(), read_slice(), read_text(), _runs_md(), _table_md()

### Community 62 - "google_login.py"
Cohesion: 0.18
Nodes (5): auth_url(), challenge(), decode_id_token(), exchange(), PendingLogins

### Community 63 - "instructions.py"
Cohesion: 0.16
Nodes (9): _fallbacks(), parse_profiles(), parse_tasks(), Profile, TaskModel, test_parse_profiles_table_and_defaults(), test_shipped_model_shift_has_the_image_task_and_still_all_profiles(), test_tasks_fall_back_to_defaults_when_missing_or_broken() (+1 more)

### Community 64 - "tray_icon.py"
Cohesion: 0.09
Nodes (9): make_icon(), write_ico(), Tray, command(), is_enabled(), migrate(), set_enabled(), is_frozen() (+1 more)

### Community 65 - "ToolContext"
Cohesion: 0.32
Nodes (13): ToolContext, _read(), _agenda(), _complete_task(), _config(), _create_event(), _create_task(), _list_tasks() (+5 more)

### Community 66 - "conftest.py"
Cohesion: 0.12
Nodes (15): agent(), FakeAgent, FakeZalo, make_bot(), factory(), make_settings(), zalo(), test_fallback_models_setting() (+7 more)

### Community 67 - "Execution Steps"
Cohesion: 0.12
Nodes (15): 1. Initialize Convergence Context, 2. Load Artifacts (Progressive Disclosure), 3. Build the Intent Inventory, 4. Assess the Codebase and Classify Findings, 5. Assign Severity, 6. Present the In-Session Findings Summary, 7. Append Convergence Tasks (or report converged), 8. Provide Next Actions (Handoff) (+7 more)

### Community 68 - "test_google_login.py"
Cohesion: 0.12
Nodes (18): approve(), clean_env(), fake_google(), exchange(), id_token(), local(), make_client(), no_web() (+10 more)

### Community 69 - "test_documents.py"
Cohesion: 0.16
Nodes (8): ctx_for(), test_broken_docx_gives_a_readable_error(), test_chats_are_isolated_and_names_cannot_escape(), test_create_never_overwrites_and_supports_markdown(), test_create_read_edit_flow_queues_files_and_counts_limit(), test_limits_and_errors_do_not_queue_or_count(), test_tools_hidden_when_off(), tool()

### Community 70 - "PromptBuilder"
Cohesion: 0.13
Nodes (9): _CachedFile, PromptBuilder, test_prompt_builder_reads_workspace_and_strips_comments(), test_prompt_builder_without_files(), test_prompt_tells_model_the_sender_role(), build(), test_prompt_picks_up_a_new_file_and_falls_back_without_system(), test_prompt_reads_every_document_in_the_workspace() (+1 more)

### Community 71 - "test_filter.py"
Cohesion: 0.19
Nodes (26): agent(), decide(), decide_with(), _gemini(), make_filter(), factory(), msg(), _Ok (+18 more)

### Community 72 - "Feature Specification: [FEATURE NAME]"
Cohesion: 0.15
Nodes (12): Assumptions, Edge Cases, Feature Specification: [FEATURE NAME], Functional Requirements, Key Entities *(include if feature involves data)*, Measurable Outcomes, Requirements *(mandatory)*, Success Criteria *(mandatory)* (+4 more)

### Community 76 - "command_line.py"
Cohesion: 0.09
Nodes (20): _attach_parent_console(), _build_agent(), _console(), ConsoleZalo, _health(), main(), _prepare_home(), _run() (+12 more)

### Community 77 - "Cách dùng bot trên Zalo"
Cohesion: 0.05
Nodes (35): Giao diện quản lý web (127.0.0.1:8081), Tool tự viết (custom_tools), README (Bot trợ lý Zalo Gemini), Gemini agent, Đăng nhập Google trang quản lý (ADMIN_EMAIL), Memorydata và Session, Bộ lọc tin nhóm, Chạy trên acc Zalo cá nhân (zlapi, QR) (+27 more)

### Community 78 - "Real mistakes"
Cohesion: 0.13
Nodes (14): 1. A human already answered, 2. Joining someone else's game, 3. Keyword, wrong meaning, 4. A reply turned into a task, 5. A gift treated as an order, 6. A group question answered first, Also stay quiet when, Correct case (+6 more)

### Community 80 - "editor.py"
Cohesion: 0.21
Nodes (8): add_markdown(), flush(), _cells(), _inline(), markdown_to_docx(), _rule(), _style(), _table()

### Community 82 - "test_assign_events.py"
Cohesion: 0.06
Nodes (15): FakeWeb, basic(), calbot(), ctx(), test_assign_sends_people_and_source_and_reports_unlinked(), test_basic_can_only_assign_to_self(), test_basic_edits_only_own_events(), test_leader_assigns_to_team() (+7 more)

### Community 84 - "test_web_fixes.py"
Cohesion: 0.18
Nodes (14): oembed(), public_dns(), read(), serve(), test_blocked_site_gets_clear_message(), test_brave_search_errors(), test_brave_search_parses_results(), test_user_agent_carries_contact_only_when_set() (+6 more)

### Community 86 - "Ba vai trò: basic-user, leader, owner"
Cohesion: 0.40
Nodes (6): ASSIGN_ALLOWED / SCHEDULE_OWNER_ONLY, Giao lịch cho người trong nhóm (giao_lich, sua_lich, huy_lich), Lịch riêng của chủ web (them_lich_hen, xem_lich...), Ba vai trò: basic-user, leader, owner, Web bot lịch iforgotmywayhome (SCHEDULE_API_KEY), Lệnh trên Zalo (/allow, /mode, /team...)

### Community 88 - "cloudflare.py"
Cohesion: 0.18
Nodes (4): KeyEntry, CloudflareProvider, GeminiProvider, _genai_client()

### Community 93 - "fence/SYSTEM.md"
Cohesion: 0.50
Nodes (3): Cách trả lời, Giới hạn, Vai trò

### Community 94 - "remote_server.py"
Cohesion: 0.13
Nodes (21): blocked(), call_sync(), _check_status(), _client(), configured(), download_sync(), _explain(), json_request() (+13 more)

### Community 98 - "web_reader.py"
Cohesion: 0.08
Nodes (15): brave_search(), configure(), extract_basic(), extract_main(), fetch_page(), FetchError, _read_page(), _read_youtube() (+7 more)

### Community 99 - "speckit-plan/SKILL.md"
Cohesion: 0.18
Nodes (10): Completion Report, Done When, Key rules, Mandatory Post-Execution Hooks, Outline, Phase 0: Outline & Research, Phase 1: Design & Contracts, Phases (+2 more)

### Community 101 - "ImageAgent"
Cohesion: 0.21
Nodes (8): image_bot(), ImageAgent, ImageZalo, pictures(), test_generated_images_are_sent_before_the_text_and_counted(), test_image_send_failure_is_retried_dead_lettered_and_the_user_is_told(), test_replies_without_images_are_unchanged(), test_zalo_without_image_support_gets_a_clear_notice_without_retries()

### Community 103 - "HistoryStore"
Cohesion: 0.24
Nodes (5): HistoryStore, 11.5 Bảo mật (quan trọng nhất của phần này), clear_history(), test_history_tail_trim_and_safe_filename(), test_history_view_and_toggle()

### Community 105 - "ModelCalls"
Cohesion: 0.20
Nodes (6): ModelCalls, ImageResult, calls(), test_generate_image_reports_models_without_a_key_or_without_image_support(), test_generate_image_tries_fallbacks_only_for_retryable_errors(), test_model_calls_routes_models_to_their_key()

### Community 107 - "SYSTEM.md"
Cohesion: 0.50
Nodes (3): Cách trả lời, Giới hạn, Vai trò

### Community 114 - "test_send_image.py"
Cohesion: 0.22
Nodes (9): image_size(), ThreadType, ImageApi, jpeg(), png(), test_image_size_reads_png_and_jpeg_headers(), test_personal_send_image_unknown_format_and_errors(), test_personal_send_image_uses_real_size_caption_and_chat_type() (+1 more)

### Community 116 - "test_transient_errors_are_retried_but_others_are_not"
Cohesion: 0.14
Nodes (8): KeyBook, test_reply_drops_thinking_when_model_rejects_it(), generate_content(), test_reply_retries_once_on_timeout(), generate_content(), test_transient_errors_are_retried_but_others_are_not(), generate_content(), __init__()

### Community 117 - "shutil"
Cohesion: 0.31
Nodes (8): append_markdown(), backup(), _open(), overwrite_markdown(), _paragraphs(), _replace_in_paragraph(), replace_text(), restore()

### Community 118 - "4. Phần B — phần JavaScript/CSS chèn vào `graph.html`"
Cohesion: 0.22
Nodes (9): 4. Phần B — phần JavaScript/CSS chèn vào `graph.html`, B1. Màu và hình nút, B2. Đường nối: phân loại và màu, B3. Vòng toà, B4. Viền cộng đồng, B5. Bấm để làm sáng, B6. Nút chú thích góc trên bên trái, B7. Danh sách cộng đồng bên phải (của graphify) (+1 more)

### Community 122 - "instructions.py"
Cohesion: 0.17
Nodes (10): FilterInstructions, ask(), CapturingAgent, msg(), test_filter_uses_apartment_instructions_else_default(), test_reads_every_doc_skips_hidden_and_comments(), test_reloads_when_file_changes(), test_shipped_model_shift_guide_covers_every_profile() (+2 more)

### Community 128 - "DailyCounter"
Cohesion: 0.21
Nodes (5): ImageLimit, DailyCounter, configure(), test_image_limit_per_day_and_per_user_hour(), test_image_limit_zero_means_unlimited_and_failed_runs_cost_nothing()

### Community 129 - "model_calls/__init__.py"
Cohesion: 0.18
Nodes (5): env_lookup(), settings_lookup(), lookup(), playground(), test_settings_lookup_prefers_running_settings_then_environment()

### Community 134 - "assign_events.py"
Cohesion: 0.18
Nodes (19): fold(), _assign(), _cancel(), _event_fields(), _event_id(), _forget(), _is_own(), _list() (+11 more)

### Community 135 - "documents.py"
Cohesion: 0.14
Nodes (7): DocLimit, configure(), DocConfig, _guard(), _queue(), OutgoingFile, P1. Tách PyloS khỏi web: chỉ còn API bot lịch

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

### Community 160 - "send_file"
Cohesion: 0.13
Nodes (6): ZaloError, ZaloUnsupported, _decoded(), FileDoneWatcher, send_file(), flaky()

### Community 161 - "json"
Cohesion: 0.24
Nodes (9): load_session(), make(), test_link_card_becomes_text(), test_media_without_url_is_not_media(), test_photo_keeps_url_and_caption(), test_sticker_file_and_unknown_are_not_media(), test_text_unchanged(), test_voice_and_video() (+1 more)

### Community 162 - "Implementation Plan: [FEATURE]"
Cohesion: 0.22
Nodes (8): Complexity Tracking, Constitution Check, Documentation (this feature), Implementation Plan: [FEATURE], Project Structure, Source Code (repository root), Summary, Technical Context

### Community 163 - "11. Kế hoạch: giao diện quản lý bot (web dashboard)"
Cohesion: 0.18
Nodes (11): 11.10 Cần bạn xác nhận trước khi làm, 11.11 Tiến độ (2026-10-22), 11.1 Mục tiêu, 11.2 Kiến trúc, 11.3 Các trang, 11.4 API (JSON, dưới `/api`), 11.6 Việc phải bổ sung vào bot hiện có, 11.7 Thư mục dự kiến (+3 more)

### Community 164 - "test_regions_file.py"
Cohesion: 0.28
Nodes (4): B6. Phía PyloS, region_of(), test_every_file_under_a_building_lands_in_that_building(), test_tests_and_root_files_have_their_regions()

### Community 165 - "speckit-checklist/SKILL.md"
Cohesion: 0.25
Nodes (7): Anti-Examples: What NOT To Do, Checklist Purpose: "Unit Tests for English", Example Checklist Types & Sample Items, Execution Steps, Post-Execution Checks, Pre-Execution Checks, User Input

### Community 166 - "_zalo_login"
Cohesion: 0.15
Nodes (15): _zalo_login(), on_update(), apply_session(), save_qr_png(), ZaloSession, read_settings(), remote_login_poll(), remote_logout() (+7 more)

### Community 167 - ".handle"
Cohesion: 0.17
Nodes (8): CommandHandler, describe_mode(), describe_model(), parse_command(), ParsedCommand, _pick_people(), test_parse_command(), test_pick_people_prefers_real_tags_and_skips_bot()

### Community 168 - "speckit-clarify/SKILL.md"
Cohesion: 0.29
Nodes (6): Completion Report, Done When, Mandatory Post-Execution Hooks, Outline, Pre-Execution Checks, User Input

### Community 170 - "speckit-implement/SKILL.md"
Cohesion: 0.29
Nodes (6): Completion Report, Done When, Mandatory Post-Execution Hooks, Outline, Pre-Execution Checks, User Input

### Community 171 - "speckit-constitution/SKILL.md"
Cohesion: 0.33
Nodes (5): Outline, Post-Execution Checks, Pre-Execution Checks, Scope Guard, User Input

### Community 172 - "test_entrypoints.py"
Cohesion: 0.08
Nodes (15): check_dir(), check_exe(), main(), secrets_from_env(), folders(), test_every_zone_has_its_agreed_buildings(), test_four_zones_exactly(), test_lobby_dispatch_imports() (+7 more)

### Community 173 - "[CHECKLIST TYPE] Checklist: [FEATURE NAME]"
Cohesion: 0.40
Nodes (4): [Category 1], [Category 2], [CHECKLIST TYPE] Checklist: [FEATURE NAME], Notes

### Community 174 - "Model keys"
Cohesion: 0.50
Nodes (3): cloudflare-main, gemini-main, Model keys

### Community 175 - "test_model_calls.py"
Cohesion: 0.31
Nodes (8): catalog(), test_bad_entries_are_skipped_with_a_warning_and_never_print_secrets(), test_catalog_reloads_when_the_file_changes(), test_entries_for_the_admin_page_hold_no_secret_values(), test_gemini_provider_keeps_one_client_per_key_and_renews_it_when_the_key_changes(), test_key_with_unset_variable_is_unusable_and_warns_once(), test_model_in_two_keys_uses_the_first(), test_resolve_gives_key_provider_and_extra_variables()

### Community 176 - "AdminDevices"
Cohesion: 0.35
Nodes (3): AdminDevices, test_device_keys_expire_and_same_machine_replaces_old_key(), test_device_keys_survive_restart_and_are_stored_hashed()

### Community 177 - "userdata_paths.py"
Cohesion: 0.11
Nodes (11): hut_media_dir(), hut_file(), safe_name(), atomic_write_text(), app_home(), _backup_for_huts(), _writable(), _create() (+3 more)

### Community 178 - "qr_login.py"
Cohesion: 0.26
Nodes (4): cookies_for(), make_imei(), test_cookies_for_prefers_specific_domain(), test_full_qr_flow_returns_session_with_chat_cookies()

### Community 180 - "12. Kế hoạch: file .exe mở giao diện quản lý bot (Windows)"
Cohesion: 0.17
Nodes (12): 12.10 Cần bạn xác nhận trước khi làm, 12.11 Tiến độ (2026-10-22), 12.1 Mục tiêu, 12.2 Chọn cách làm, 12.3 Kiến trúc, 12.4 Biểu tượng khay (system tray), 12.5 Những chỗ trong code hiện tại phải sửa để đóng gói được, 12.6 Đóng gói (+4 more)

### Community 181 - "server_client.py"
Cohesion: 0.25
Nodes (5): base_url(), configured(), env_values(), request(), server_config()

### Community 182 - "create_app"
Cohesion: 0.18
Nodes (8): create_app(), health(), webhook(), 4. Cấu trúc thư mục, 4a. Cấu hình và bí mật để trống, 4b. Lưu trữ `.txt` và workspace `.md`, history(), test_webhook_checks_secret_and_forwards_payload()

### Community 183 - "5. Phần C — kiểm thử"
Cohesion: 0.33
Nodes (5): 5. Phần C — kiểm thử, C1. Test tự động (`tests/lobby/atlas/test_region_map.py`, thêm), C2. Kiểm tra bằng mắt (mở `graphify-out/graph.html`), C3. Hiệu năng, groups()

### Community 184 - "FailedStore"
Cohesion: 0.18
Nodes (5): FailedStore, change(), change(), done_file(), test_failed_list_and_dismiss()

### Community 185 - "rollback"
Cohesion: 0.52
Nodes (5): _rollback(), hold_state(), last_good(), rollback(), rollback_status()

### Community 186 - "AdminSessions"
Cohesion: 0.29
Nodes (4): 3. PyloS, P2. Đăng nhập Google riêng của PyloS, P3. Giao diện PyloS: vàng sáng + đen khối, AdminSessions

### Community 187 - "Model shift: which kind of work is this, and which model runs it?"
Cohesion: 0.29
Nodes (6): How to choose (your job), Keep or switch, Model shift: which kind of work is this, and which model runs it?, Profile table (read by the code), Task models (read by the code), Things you do not decide

### Community 188 - "test_zalo_qr_login_saves_session_and_enables_personal"
Cohesion: 0.50
Nodes (3): test_zalo_qr_login_saves_session_and_enables_personal(), report(), run()

### Community 189 - "test_tavily.py"
Cohesion: 0.23
Nodes (6): fresh_config(), serve(), test_tavily_errors(), test_tavily_network_error(), test_tavily_sends_bearer_key_and_parses_results(), test_tavily_without_answer_has_no_answer_key()

### Community 191 - "_fails_over"
Cohesion: 0.33
Nodes (3): _fails_over(), _is_transient(), _rejects_thinking()

### Community 192 - "test_bot_split.py"
Cohesion: 0.43
Nodes (5): send(), test_failed_part_stops_and_keeps_the_rest(), test_multiline_reply_goes_as_separate_messages(), test_reply_split_off_sends_one_message(), test_two_sends_to_one_chat_do_not_interleave()

### Community 193 - "test_memorydata.py"
Cohesion: 0.53
Nodes (5): lines(), send(), test_every_message_logged_but_only_passed_ones_reach_session(), test_not_allowed_chat_is_not_logged(), test_store_trims_when_over_keep()

### Community 194 - "FakeModels"
Cohesion: 0.33
Nodes (4): FakeModels, grounded(), test_search_uses_only_google_search_tool_and_returns_sources(), test_watch_video_sends_youtube_uri_at_low_resolution()

### Community 196 - "owner_commands.py"
Cohesion: 0.17
Nodes (8): help_text(), allows(), required_role(), role_of(), role(), test_allows(), test_required_role(), test_role_of()

### Community 208 - ".login"
Cohesion: 0.17
Nodes (5): install_hook(), wrapped(), _import_zlapi(), _is_network_error(), test_network_errors_are_detected_through_zlapi_wrapping()

## Knowledge Gaps
- **10 isolated node(s):** `zalo-assistant-bot`, `gateway (bot chạy nền)`, `Chạy 24/7 bằng Task Scheduler`, `Tool tự viết (custom_tools)`, `Đăng nhập Google trang quản lý (ADMIN_EMAIL)` (+5 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1139 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **74 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `config.py` to `handover_job.py`, `handover.py`, `InstanceLock`, `IncomingMessage`, `pathlib`, `documents.py`, `split_message`, `os`, `Desktop`, `create_app`, `Settings`, `personal_account.py`, `PersonalZalo`, `11. Kế hoạch: giao diện quản lý bot (web dashboard)`, `_zalo_login`, `MemoryDataStore`, `message_handler.py`, `Bot`, `rollback`, `test_handover.py`, `test_vps_supervisor.py`, `conftest.py`, `command_line.py`, `remote_server.py`, `instructions.py`?**
  _High betweenness centrality (0.096) - this node is a cross-community bridge._
- **Are the 79 inferred relationships involving `Settings` (e.g. with `_admin()` and `_build_agent()`) actually correct?**
  _`Settings` has 79 INFERRED edges - model-reasoned connections that need verification._
- **What connects `zalo-assistant-bot`, `gateway (bot chạy nền)`, `Chạy 24/7 bằng Task Scheduler` to the rest of the system?**
  _10 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `JsonLinesFile` be split into smaller, more focused modules?**
  _Cohesion score 0.14492753623188406 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `model_calls/__init__.py`, `handover_job.py`, `test_admin.py`, `pathlib`, `split_message`, `os`, `Desktop`, `agent_tools/__init__.py`, `Settings`, `_zalo_login`, `config.py`, `Turn`, `AdminContext`, `AdminDevices`, `GeminiAgent`, `MemoryDataStore`, `ZaloClient`, `message_handler.py`, `create_app`, `rollback`, `test_handover.py`, `AdminSessions`, `test_vps_supervisor.py`, `google_login.py`, `ToolContext`, `test_google_login.py`, `PromptBuilder`, `failed_action`, `command_line.py`, `remote_server.py`, `HistoryStore`, `ModelCalls`?**
  _High betweenness centrality (0.064) - this node is a cross-community bridge._
- **Are the 14 inferred relationships involving `create_app()` (e.g. with `ConfigError` and `Settings`) actually correct?**
  _`create_app()` has 14 INFERRED edges - model-reasoned connections that need verification._
- **Should `handover_job.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12162162162162163 - nodes in this community are weakly interconnected._