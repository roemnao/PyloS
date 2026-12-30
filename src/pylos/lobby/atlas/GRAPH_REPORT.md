# Graph Report - multi-agent-system-51a44f  (2026-12-30)

## Corpus Check
- 271 files · ~213,349 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 21 file(s) not represented in the graph (top: .woff2 9, (none) 6, .css 2)

## Summary
- 3774 nodes · 9434 edges · 226 communities (153 shown, 73 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 1033 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `9791eee4`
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
- JsonObjectFile
- admin_page.js
- create_app
- agent_tools/__init__.py
- _example.py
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
- push
- StateStore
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
- json
- Execution Steps
- test_google_login.py
- web_reader.py
- test_updater.py
- FakeWeb
- Feature Specification: [FEATURE NAME]
- admin_web_server.py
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
- long_term_memory.py
- speckit-plan/SKILL.md
- ImageAgent
- 11. Kế hoạch: giao diện quản lý bot (web dashboard)
- gateway (bot chạy nền)
- ModelCalls
- SYSTEM.md
- zalo-assistant-bot
- mention_tags.py
- .login
- owner_commands.py
- 4. Phần B — phần JavaScript/CSS chèn vào `graph.html`
- instructions.py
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
- .handle_message
- speckit-clarify/SKILL.md
- speckit-implement/SKILL.md
- speckit-constitution/SKILL.md
- experience.py
- [CHECKLIST TYPE] Checklist: [FEATURE NAME]
- Model keys
- test_model_calls.py
- AdminDevices
- remote_server.py
- check_secrets.py
- test_zalo_qr_login_saves_session_and_enables_personal
- test_personal_media.py
- AgentProfile
- ConfigError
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
- test_memorydata.py
- chat_room.py
- ChatRoom
- test_city_skeleton.py
- room_settings.py
- test_self_review.py
- glossary_terms.py
- agents_api.py
- Kế hoạch: Server Bot Zalo chạy Agent (AI)
- message_handler.py
- Giao diện quản lý web (127.0.0.1:8081)
- _gemini
- test_agents_api.py
- path_guard.py
- AdminSessions
- trace_chat
- 12. Kế hoạch: file .exe mở giao diện quản lý bot (Windows)
- create_app
- make_icon
- test_filter_apartment.py
- RoomAgent
- test_no_web_coupling.py
- COORDINATOR.md
- FileDoneWatcher
- Khoa
- Mira
- call_agent.py
- test_word_is_saved_only_from_the_message_being_answered

## God Nodes (most connected - your core abstractions)
1. `Settings` - 124 edges
2. `create_app()` - 106 edges
3. `event()` - 97 edges
4. `now_ms()` - 78 edges
5. `Bot` - 75 edges
6. `ToolContext` - 71 edges
7. `send()` - 56 edges
8. `IncomingMessage` - 52 edges
9. `Turn` - 48 edges
10. `ToolRegistry` - 44 edges

## Surprising Connections (you probably didn't know these)
- `Hard rules` --references--> `migrate_to_city()`  [INFERRED]
  CLAUDE.md → src/pylos/lobby/dispatch/shared/userdata_paths.py
- `B6. Phía PyloS` --references--> `region_of()`  [INFERRED]
  src/pylos/management/owner/private_plans/graphify_regions_plan.md → tests/lobby/atlas/test_regions_file.py
- `W1. Một kiểu đăng nhập (Gmail) + phân quyền Owner / Technician / User + gộp về một tên miền` --references--> `role()`  [INFERRED]
  src/pylos/management/managers/plans/KE-HOACH-CAP-NHAT-2026-11-01.md → tests/lobby/dispatch/test_roles.py
- `P2. Đăng nhập Google riêng của PyloS` --references--> `id_token()`  [INFERRED]
  src/pylos/management/managers/plans/KE-HOACH-CAP-NHAT-2026-11-01.md → tests/management/owner/test_google_login.py
- `test_logging_without_console()` --calls--> `setup_logging()`  [INFERRED]
  tests/gate/side_gate/test_desktop.py → src/pylos/gate/main_gate/logs/log_files.py

## Import Cycles
- None detected.

## Communities (226 total, 73 thin omitted)

### Community 0 - "JsonLinesFile"
Cohesion: 0.10
Nodes (14): FailedStore, SeenStore, JsonLinesFile, _failed(), test_group_leaders_persist_and_old_records_load(), test_group_store_seed_and_persist(), test_group_teams_and_leader_added_by(), test_history_tail_trim_and_safe_filename() (+6 more)

### Community 1 - "handover_job.py"
Cohesion: 0.12
Nodes (24): _bundle_path(), current(), Job, JobError, precheck(), _rollback_local(), work(), _rollback_remote() (+16 more)

### Community 2 - "schedule_web.py"
Cohesion: 0.41
Nodes (10): _agenda(), _complete_task(), _config(), _create_event(), _create_task(), _list_tasks(), _note(), _owner_only() (+2 more)

### Community 3 - "event"
Cohesion: 0.09
Nodes (58): event(), said(), send(), shift_bot(), test_agent_error_sends_apology(), test_allow_all_chats_answers_everywhere_but_deny_still_blocks(), test_allow_all_off_by_default(), test_assign_allowed_all_still_opens_everyone() (+50 more)

### Community 4 - "test_admin.py"
Cohesion: 0.05
Nodes (14): _NowTimer, test_bot_control_uses_gateway(), test_group_changes_reach_running_bot_without_clobbering(), test_groups_list_shows_leaders(), test_long_term_memory_api_returns_md_files_of_that_chat(), test_memorydata_api_shows_filter_result_and_respects_history_switch(), test_model_retry_minutes_is_a_setting(), test_page_and_every_asset_it_links_are_served() (+6 more)

### Community 5 - "InstanceLock"
Cohesion: 0.06
Nodes (33): _prepare_home(), setup_logging(), _message_box(), run_gui(), gui_running(), AlreadyRunning, InstanceLock, ensure_admin_token() (+25 more)

### Community 6 - "Kế hoạch cập nhật 01/11/2026: tách PyloS, giao diện mới, web người dùng đầy đủ, phân quyền, Google Lịch tự động"
Cohesion: 0.17
Nodes (11): 0. Mốc ban đầu (đã kiểm tra ngày 01/11/2026), 1.1 PyloS đang phụ thuộc web ở những chỗ không liên quan tới giao lịch, 1.2 Web có hai tên miền và hai kiểu tài khoản, 1.3 Vì sao đồng bộ Google Lịch "mỗi giờ phải bấm lại, một lúc lại out", 1. Hiện trạng: những chỗ đang dính nhau và đang lỗi, 2. Quyết định đã chốt (hỏi lại người yêu cầu ngày 01/11/2026), 5. Thứ tự đưa lên production, 6. Kiểm thử toàn hệ thống (sau bước 8 của mục 5) (+3 more)

### Community 7 - "MessageFilter"
Cohesion: 0.11
Nodes (3): Decision, MessageFilter, IncomingMessage

### Community 8 - "Settings"
Cohesion: 0.18
Nodes (12): backup_dir(), export_bundle(), HandoverError, import_bundle(), _prune_backups(), read_manifest(), _skip(), _sources() (+4 more)

### Community 9 - "split_message"
Cohesion: 0.13
Nodes (18): _blocks(), _max_prefix(), _merge(), split_message(), split_reply(), utf16_len(), test_code_block_and_list_stay_together(), test_line_paragraph_off() (+10 more)

### Community 10 - "test_desktop.py"
Cohesion: 0.09
Nodes (7): test_autostart_registry_roundtrip(), test_desktop_bot_actions_report_to_tray(), test_env_template_keeps_data_inside_the_city(), test_frozen_child_gets_its_own_unpack_dir(), test_logging_without_console(), test_no_visible_subprocess_calls_left_in_source(), test_system_commands_never_open_a_console_window()

### Community 11 - "Envelope"
Cohesion: 0.13
Nodes (8): Bus, InProcessBus, Envelope, EnvelopeLog, test_delivers_to_sync_and_async_handlers(), test_failing_handler_does_not_block_others(), test_log_has_metadata_but_never_the_payload(), test_overhead_per_message_is_far_below_one_second()

### Community 12 - "HistoryStore"
Cohesion: 0.14
Nodes (6): ActiveModelStore, HistoryStore, hut_file(), clear_history(), test_group_model_mode_and_held_model_are_exposed(), test_history_view_and_toggle()

### Community 13 - "qr_login.py"
Cohesion: 0.09
Nodes (15): apply_session(), Cancelled, cookies_for(), make_imei(), QrLogin, QrLoginError, QrStatus, ZaloSession (+7 more)

### Community 14 - "check_url"
Cohesion: 0.12
Nodes (6): check_url(), _forbidden(), fake_dns(), test_internal_or_odd_urls_are_blocked(), test_public_urls_are_allowed(), test_unresolvable_host_is_reported()

### Community 15 - "Desktop"
Cohesion: 0.07
Nodes (11): Desktop, watch(), work(), work(), update_flag_file(), Tray, command(), is_enabled() (+3 more)

### Community 16 - "catalog.py"
Cohesion: 0.17
Nodes (6): ModelCatalog, parse_keys(), _Raw, _split(), test_missing_file_means_every_model_uses_the_default_key(), test_shipped_model_keys_file_parses_and_lists_the_image_models()

### Community 17 - "JsonObjectFile"
Cohesion: 0.10
Nodes (8): StatsStore, UsageStore, JsonObjectFile, test_object_file_recovers_from_corruption(), test_usage_store_rolls_over_by_day(), test_usage_store_shared_between_processes(), test_groups_list_includes_seen_but_not_allowed_chats(), test_status_reports_alerts_and_stats()

### Community 18 - "admin_page.js"
Cohesion: 0.06
Nodes (105): W4. Giao diện web gộp: phần sử dụng đầy đủ + mục Tài khoản riêng + Quản trị theo quyền, ago(), api(), ApiError, applyTarget(), boot(), buildNav(), bytesText() (+97 more)

### Community 19 - "create_app"
Cohesion: 0.08
Nodes (41): create_app(), auth_options(), _base_url(), config_error(), devices(), google_begin(), google_callback(), google_poll() (+33 more)

### Community 20 - "agent_tools/__init__.py"
Cohesion: 0.10
Nodes (12): discover(), _load_external(), Tool, ToolRegistry, tools(), test_gemini_classify_requests_json_and_counts_tokens(), test_external_tools_are_loaded_and_broken_ones_skipped(), test_tools_hidden_when_disabled() (+4 more)

### Community 22 - "Settings"
Cohesion: 0.08
Nodes (53): _admin(), _health(), main(), _resume_bot(), _update(), clear_pid(), clear_standby(), _end_task() (+45 more)

### Community 23 - "steps"
Cohesion: 0.06
Nodes (30): args, inputs, integration, spec, default, prompt, type, any (+22 more)

### Community 24 - "4. Các bước"
Cohesion: 0.15
Nodes (13): 4. Các bước, B0. Sao lưu và chốt phiên bản, B10. Kiểm bằng mắt, B11. Khi nâng cấp graphify, B12. Hoàn tất, B1. Tạo thư mục nguồn `SRC`, B2. Chuyển code từ `region_map.py` sang `SRC\regions\` (giữ nguyên hành vi), B3. Ba cách chia vùng (`zoning.py`) (+5 more)

### Community 25 - "test_media_fetch.py"
Cohesion: 0.19
Nodes (10): hut_media_dir(), MediaStore, _read_rows(), _write_rows(), store_file(), test_chat_id_cannot_escape_huts(), test_prune_removes_old_files_and_empty_dir(), test_save_prunes_expired_siblings() (+2 more)

### Community 26 - "common.ps1"
Cohesion: 0.16
Nodes (19): Find-SpecifyRoot(), Format-SpecKitCommand(), Get-CurrentBranch(), Get-FeaturePathsEnv(), Get-InvokeSeparator(), Get-NormalizedPriority(), Get-Python3Command(), Get-RepoRoot() (+11 more)

### Community 27 - "pytest"
Cohesion: 0.25
Nodes (11): AccessDenied, city(), ok(), test_case_tricks_do_not_work_on_windows(), test_closed_places_are_refused_for_bots(), test_hut_only_for_the_person_being_served(), test_in_a_group_only_the_group_hut_is_open(), test_open_places_and_own_apartment_are_allowed() (+3 more)

### Community 28 - "LongTermMemory"
Cohesion: 0.16
Nodes (8): safe_name(), LongTermMemory, MemoryFile, long_term_memory(), memory(), test_append_only_and_safe_to_run_twice(), test_daily_limit_and_input_cleanup(), test_read_clips_oldest_entries_and_skips_files_without_description()

### Community 29 - "test_send_file.py"
Cohesion: 0.07
Nodes (29): image_size(), ActivityStore, FakeApi, FakeMessage, make_personal(), test_listener_thread_dispatches_to_event_loop(), test_members_merge_group_list_and_recent_speakers(), test_names_learned_from_incoming_tags() (+21 more)

### Community 30 - "test_conversation.py"
Cohesion: 0.13
Nodes (36): agent(), bot_reply(), chat(), decide(), flt(), human(), msg(), passed() (+28 more)

### Community 31 - "test_documents_flow.py"
Cohesion: 0.15
Nodes (20): strip_fake_notes(), cdn(), docs(), DocZalo, FakingAgent, file_msg(), make(), NoFileZalo (+12 more)

### Community 32 - "PersonalZalo"
Cohesion: 0.08
Nodes (16): Quote, _as_dict(), attachment_of(), _log_failure(), _mention_ids(), _mention_list(), mention_names(), PersonalZalo (+8 more)

### Community 33 - "Đưa bản đồ vùng vào thẳng graphify — kế hoạch chi tiết"
Cohesion: 0.22
Nodes (7): 0. Kết quả cần đạt, 1. Hiện trạng đã kiểm (không cần dò lại), 2. Kiến trúc sau khi sửa, 3. Định dạng chung: file phân vùng (`regions.json`), 5. Lỗi có thể xảy ra, 6. Thứ tự làm và điều kiện xong, Đưa bản đồ vùng vào thẳng graphify — kế hoạch chi tiết

### Community 34 - "Tasks: [FEATURE NAME]"
Cohesion: 0.07
Nodes (26): Dependencies & Execution Order, Format: `[ID] [P?] [Story] Description`, Implementation for User Story 1, Implementation for User Story 2, Implementation for User Story 3, Implementation Strategy, Incremental Delivery, MVP First (User Story 1 Only) (+18 more)

### Community 35 - "gemini_agent.py"
Cohesion: 0.11
Nodes (10): Agent, AgentReply, EchoAgent, _fails_over(), done(), _is_transient(), _rejects_thinking(), ToolStep (+2 more)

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
Cohesion: 0.16
Nodes (18): _rollback(), _drop_map_changes(), _find_uv(), _git(), hold_state(), install_libs(), last_good(), mark_good() (+10 more)

### Community 40 - "GroupStore"
Cohesion: 0.13
Nodes (8): GroupState, GroupStore, change(), change(), change(), _mtime(), _private_name(), trace_chats()

### Community 41 - "test_web_reader.py"
Cohesion: 0.13
Nodes (24): html_response(), public_dns(), read(), search_call(), serve(), test_disabled_tool_cannot_be_called(), test_http_error_is_reported(), test_huge_page_is_cut_not_loaded_whole() (+16 more)

### Community 42 - "documents.py"
Cohesion: 0.10
Nodes (23): _check(), configure(), _create(), DocConfig, _edit(), _folder(), _guard(), _list() (+15 more)

### Community 43 - "test_agent.py"
Cohesion: 0.20
Nodes (33): Turn, api_error(), chain_agent(), keyed_agent(), make_agent(), PerModel, response(), resting_agent() (+25 more)

### Community 44 - "test_transient_errors_are_retried_but_others_are_not"
Cohesion: 0.14
Nodes (8): KeyBook, test_reply_drops_thinking_when_model_rejects_it(), generate_content(), test_reply_retries_once_on_timeout(), generate_content(), test_transient_errors_are_retried_but_others_are_not(), generate_content(), __init__()

### Community 45 - "Turn"
Cohesion: 0.22
Nodes (13): FakeFiles, grounded(), make(), media_file(), test_expired_file_uri_uploads_again(), test_inline_budget_is_shared_across_turns(), test_large_photo_is_uploaded(), test_small_photo_is_inlined() (+5 more)

### Community 46 - "AdminContext"
Cohesion: 0.11
Nodes (10): health(), 4. Cấu trúc thư mục, 4a. Cấu hình và bí mật để trống, 4b. Lưu trữ `.txt` và workspace `.md`, history(), client(), seen(), test_http_remote_url_is_refused() (+2 more)

### Community 47 - "google_login.py"
Cohesion: 0.16
Nodes (6): auth_url(), challenge(), decode_id_token(), email_allowed(), exchange(), PendingLogins

### Community 48 - "ZaloClient"
Cohesion: 0.24
Nodes (4): _zalo_call(), ZaloClient, failed_action(), test_zalo_bot_mode_says_images_are_unsupported()

### Community 49 - "GeminiAgent"
Cohesion: 0.10
Nodes (8): _classify_json(), GeminiAgent, _usage_tokens(), FakeModels, test_search_uses_only_google_search_tool_and_returns_sources(), test_search_without_grounding_metadata(), test_a_client_given_directly_ignores_the_key_book(), test_watch_video_sends_youtube_uri_at_low_resolution()

### Community 50 - "command_line.py"
Cohesion: 0.07
Nodes (13): _attach_parent_console(), _build_agent(), _console(), ConsoleZalo, _mark_good(), _run(), request_stop(), watch_stop_flag() (+5 more)

### Community 51 - "push"
Cohesion: 0.22
Nodes (17): media_msg(), push(), test_download_failure_gets_notice(), test_followup_disabled_by_zero_turns(), test_followup_reattaches_recent_media_only(), test_group_caption_with_trigger_passes(), test_group_media_from_someone_else_after_call_is_ignored(), test_group_media_without_call_is_ignored() (+9 more)

### Community 52 - "StateStore"
Cohesion: 0.18
Nodes (6): run_polling(), _sleep_or_stop(), ready(), ready(), StateStore, test_polling_delivers_updates_and_survives_errors()

### Community 53 - "MemoryDataStore"
Cohesion: 0.09
Nodes (18): ArchivePlan, MemoryDataStore, memorydata_day(), memorydata_name(), _read(), memorydata(), Clock, say() (+10 more)

### Community 54 - "Bot"
Cohesion: 0.06
Nodes (5): MediaRef, Bot, run(), run(), ZaloSender

### Community 55 - "KeyEntry"
Cohesion: 0.10
Nodes (9): KeyEntry, CloudflareProvider, _describe(), GeminiProvider, _genai_client(), ImageResult, ModelCallError, sniff_image_mime() (+1 more)

### Community 56 - "httpx"
Cohesion: 0.16
Nodes (16): ctx_for(), FakeCalls, ok_json(), provider(), test_cloudflare_accepts_a_raw_image_response(), test_cloudflare_errors_are_clear_and_never_leak_the_token(), test_cloudflare_nsfw_false_positive_asks_the_model_to_rephrase(), test_cloudflare_sends_prompt_steps_and_token_and_decodes_base64() (+8 more)

### Community 57 - "steps"
Cohesion: 0.13
Nodes (14): jobs, test, name, on, pull_request, push, branches, run (+6 more)

### Community 58 - "test_handover.py"
Cohesion: 0.10
Nodes (19): clean_env(), make_side(), pair(), run_job(), running(), test_agents_and_their_personas_travel(), test_export_endpoint_returns_zip(), test_export_import_roundtrip_and_exclusions() (+11 more)

### Community 59 - "test_vps_supervisor.py"
Cohesion: 0.18
Nodes (12): make_settings(), test_api_server_returns_info_without_secrets(), test_bot_is_resumed_after_admin_restart_unless_stopped_by_hand(), test_collect_skips_systemd_on_non_systemd(), test_resume_respects_standby(), test_run_command_exits_in_standby(), test_standby_blocks_start_until_forced(), test_supervisor_value_is_validated() (+4 more)

### Community 60 - "Natural chat as Lila"
Cohesion: 0.17
Nodes (11): Habits, Humor, Layout of each reply, Natural chat as Lila, Nox, Patterns (from Vietnamese news-site comments, Nov 2026), Real examples from this person (read these first), Rules (+3 more)

### Community 61 - "reader.py"
Cohesion: 0.19
Nodes (8): _cell(), docx_to_markdown(), _is_item(), _paragraph_md(), read_slice(), read_text(), _runs_md(), _table_md()

### Community 62 - "call_trace.py"
Cohesion: 0.17
Nodes (8): CallTrace, _cut(), _output(), _part(), _plain(), serialize_contents(), _usage(), test_media_bytes_are_not_stored()

### Community 63 - "incoming_message.py"
Cohesion: 0.33
Nodes (5): parse_event(), parse_updates(), _to_ms(), test_dedupe_key_without_message_id_is_stable(), test_parse_updates_docs_sample()

### Community 64 - "os"
Cohesion: 0.14
Nodes (11): _free_port(), code_version(), collect(), _git(), last_update_run(), _latest_remote(), _memory(), _systemd_state() (+3 more)

### Community 65 - "test_filter.py"
Cohesion: 0.21
Nodes (25): agent(), decide(), decide_with(), make_filter(), factory(), msg(), reply_to(), test_ai_error_budget_and_disabled_in_mode_all() (+17 more)

### Community 66 - "json"
Cohesion: 0.09
Nodes (18): agent(), FakeZalo, make_bot(), factory(), make_settings(), web(), zalo(), test_fallback_models_setting() (+10 more)

### Community 67 - "Execution Steps"
Cohesion: 0.12
Nodes (15): 1. Initialize Convergence Context, 2. Load Artifacts (Progressive Disclosure), 3. Build the Intent Inventory, 4. Assess the Codebase and Classify Findings, 5. Assign Severity, 6. Present the In-Session Findings Summary, 7. Append Convergence Tasks (or report converged), 8. Provide Next Actions (Handoff) (+7 more)

### Community 68 - "test_google_login.py"
Cohesion: 0.11
Nodes (20): approve(), clean_env(), fake_google(), exchange(), id_token(), local(), make_client(), no_web() (+12 more)

### Community 69 - "web_reader.py"
Cohesion: 0.07
Nodes (16): brave_search(), configure(), extract_basic(), extract_main(), fetch_page(), FetchError, _read_page(), _read_youtube() (+8 more)

### Community 70 - "test_updater.py"
Cohesion: 0.14
Nodes (14): a(), git(), push_change(), push_map(), repos(), test_a_redrawn_map_does_not_block_rollback_and_resume(), test_a_redrawn_map_does_not_block_updates(), test_handwritten_map_files_are_never_dropped() (+6 more)

### Community 71 - "FakeWeb"
Cohesion: 0.13
Nodes (3): FakeWeb, calbot(), test_unlinked_sender_gets_a_helpful_message()

### Community 72 - "Feature Specification: [FEATURE NAME]"
Cohesion: 0.15
Nodes (12): Assumptions, Edge Cases, Feature Specification: [FEATURE NAME], Functional Requirements, Key Entities *(include if feature involves data)*, Measurable Outcomes, Requirements *(mandatory)*, Success Criteria *(mandatory)* (+4 more)

### Community 76 - "admin_web_server.py"
Cohesion: 0.08
Nodes (5): ZaloError, ZaloUnsupported, _decoded(), send_file(), atomic_write_text()

### Community 77 - "Việc chủ VPS làm một lần (user `em` và `pylos` không tự làm được)"
Cohesion: 0.13
Nodes (13): Cấu hình `settings.env` (máy Windows và VPS), Lỗi thường gặp, Tạo OAuth client (một lần, ~10 phút), Đăng nhập trang quản lý PyloS bằng Google, 1. Service cho bot, 2. Cho user `pylos` điều khiển đúng 2 service (chọn MỘT cách), 3. Bật chế độ systemd cho bot trên VPS, 4. nginx (+5 more)

### Community 78 - "PromptBuilder"
Cohesion: 0.11
Nodes (10): _CachedFile, PromptBuilder, test_experience_comes_last_and_is_not_filter_instructions_alone(), test_prompt_builder_reads_workspace_and_strips_comments(), test_prompt_builder_without_files(), test_prompt_tells_model_the_sender_role(), build(), test_prompt_picks_up_a_new_file_and_falls_back_without_system() (+2 more)

### Community 80 - "test_documents.py"
Cohesion: 0.15
Nodes (10): ctx_for(), test_broken_docx_gives_a_readable_error(), test_chats_are_isolated_and_names_cannot_escape(), test_create_never_overwrites_and_supports_markdown(), test_create_read_edit_flow_queues_files_and_counts_limit(), test_limits_and_errors_do_not_queue_or_count(), test_prune_removes_only_old_files(), test_tools_hidden_when_off() (+2 more)

### Community 82 - "test_assign_events.py"
Cohesion: 0.27
Nodes (11): basic(), ctx(), test_assign_sends_people_and_source_and_reports_unlinked(), test_basic_can_only_assign_to_self(), test_basic_edits_only_own_events(), test_leader_assigns_to_team(), test_list_shows_who_has_it_in_their_app(), test_my_upcoming_events() (+3 more)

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
Cohesion: 0.10
Nodes (20): SearchingAgent, private(), test_all_sources_failing_lists_reasons(), test_auto_falls_through_to_brave_when_tavily_fails(), test_auto_uses_tavily_after_gemini_quota(), test_gemini_working_never_touches_tavily(), test_no_key_and_tavily_provider_means_no_search_function(), test_tavily_counts_toward_daily_limit() (+12 more)

### Community 93 - "fence/SYSTEM.md"
Cohesion: 0.50
Nodes (3): Cách trả lời, Giới hạn, Vai trò

### Community 98 - "long_term_memory.py"
Cohesion: 0.15
Nodes (8): _clip(), _entries(), _norm(), _one_line(), _parse(), _terms(), looks_like_teaching(), test_find_terms_matches_aliases_and_keeps_vietnamese_marks()

### Community 99 - "speckit-plan/SKILL.md"
Cohesion: 0.18
Nodes (10): Completion Report, Done When, Key rules, Mandatory Post-Execution Hooks, Outline, Phase 0: Outline & Research, Phase 1: Design & Contracts, Phases (+2 more)

### Community 101 - "ImageAgent"
Cohesion: 0.21
Nodes (8): image_bot(), ImageAgent, ImageZalo, pictures(), test_generated_images_are_sent_before_the_text_and_counted(), test_image_send_failure_is_retried_dead_lettered_and_the_user_is_told(), test_replies_without_images_are_unchanged(), test_zalo_without_image_support_gets_a_clear_notice_without_retries()

### Community 103 - "11. Kế hoạch: giao diện quản lý bot (web dashboard)"
Cohesion: 0.17
Nodes (12): 11.10 Cần bạn xác nhận trước khi làm, 11.11 Tiến độ (2026-10-22), 11.1 Mục tiêu, 11.2 Kiến trúc, 11.3 Các trang, 11.4 API (JSON, dưới `/api`), 11.5 Bảo mật (quan trọng nhất của phần này), 11.6 Việc phải bổ sung vào bot hiện có (+4 more)

### Community 105 - "ModelCalls"
Cohesion: 0.12
Nodes (9): env_lookup(), ModelCalls, settings_lookup(), lookup(), playground(), calls(), test_generate_image_reports_models_without_a_key_or_without_image_support(), test_model_calls_routes_models_to_their_key() (+1 more)

### Community 107 - "SYSTEM.md"
Cohesion: 0.50
Nodes (3): Cách trả lời, Giới hạn, Vai trò

### Community 114 - "mention_tags.py"
Cohesion: 0.19
Nodes (11): add_tags(), build_mentions(), _find(), _fold_char(), fold_same_length(), _is_boundary(), _names(), utf16_len() (+3 more)

### Community 116 - ".login"
Cohesion: 0.17
Nodes (5): install_hook(), wrapped(), _import_zlapi(), _is_network_error(), test_network_errors_are_detected_through_zlapi_wrapping()

### Community 117 - "owner_commands.py"
Cohesion: 0.09
Nodes (22): CommandHandler, describe_mode(), describe_model(), help_text(), parse_command(), parse_reply_command(), ParsedCommand, _pick_people() (+14 more)

### Community 118 - "4. Phần B — phần JavaScript/CSS chèn vào `graph.html`"
Cohesion: 0.22
Nodes (9): 4. Phần B — phần JavaScript/CSS chèn vào `graph.html`, B1. Màu và hình nút, B2. Đường nối: phân loại và màu, B3. Vòng toà, B4. Viền cộng đồng, B5. Bấm để làm sáng, B6. Nút chú thích góc trên bên trái, B7. Danh sách cộng đồng bên phải (của graphify) (+1 more)

### Community 122 - "instructions.py"
Cohesion: 0.10
Nodes (12): _fallbacks(), FilterInstructions, parse_profiles(), parse_tasks(), Profile, TaskModel, test_parse_profiles_table_and_defaults(), test_shipped_model_shift_has_the_image_task_and_still_all_profiles() (+4 more)

### Community 128 - "create_image.py"
Cohesion: 0.11
Nodes (10): DocLimit, ImageLimit, DailyCounter, configure(), _create(), ImageConfig, ready(), OutgoingImage (+2 more)

### Community 129 - "Cách dùng bot trên Zalo"
Cohesion: 0.14
Nodes (12): README (Bot trợ lý Zalo Gemini), Chạy trên acc Zalo cá nhân (zlapi, QR), Chế độ webhook, Zalo Bot Platform, Ba vai trò, Các file trong thư mục này, Cách dùng bot trên Zalo, Giao lịch cho người khác (web iforgotmywayhome) (+4 more)

### Community 134 - "ToolContext"
Cohesion: 0.21
Nodes (19): _assign(), _cancel(), _event_fields(), _event_id(), _forget(), _is_own(), _list(), match_member() (+11 more)

### Community 135 - "test_entrypoints.py"
Cohesion: 0.19
Nodes (7): test_console_script_targets_exist(), test_every_module_imports(), test_every_top_level_package_is_bundled_into_the_exe(), test_exe_bundles_every_package_data_pattern_of_pylos(), test_package_data_patterns_match_files(), test_python_dash_m_bot_still_works(), top_packages()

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
Nodes (22): addressees(), aliases(), _alternations(), _answered(), called_people(), describe(), _guessed_listener(), _is_reaction() (+14 more)

### Community 161 - "test_paths.py"
Cohesion: 0.22
Nodes (10): legacy_home(), old_chat_data(), test_chat_data_moves_into_one_hut_per_person_or_group(), test_city_migration_keeps_what_is_already_in_the_new_place(), test_hut_migration_keeps_a_hut_file_that_already_exists(), test_migrates_everything_to_userdata(), test_migrates_userdata_into_the_city_with_a_backup_and_drops_the_old_workspace(), test_restores_git_tracked_defaults() (+2 more)

### Community 162 - "Implementation Plan: [FEATURE]"
Cohesion: 0.22
Nodes (8): Complexity Tracking, Constitution Check, Documentation (this feature), Implementation Plan: [FEATURE], Project Structure, Source Code (repository root), Summary, Technical Context

### Community 163 - "writer.py"
Cohesion: 0.14
Nodes (16): append_markdown(), backup(), _open(), overwrite_markdown(), _paragraphs(), _replace_in_paragraph(), replace_text(), restore() (+8 more)

### Community 164 - "test_regions_file.py"
Cohesion: 0.28
Nodes (4): B6. Phía PyloS, region_of(), test_every_file_under_a_building_lands_in_that_building(), test_tests_and_root_files_have_their_regions()

### Community 165 - "speckit-checklist/SKILL.md"
Cohesion: 0.25
Nodes (7): Anti-Examples: What NOT To Do, Checklist Purpose: "Unit Tests for English", Example Checklist Types & Sample Items, Execution Steps, Post-Execution Checks, Pre-Execution Checks, User Input

### Community 166 - "server_client.py"
Cohesion: 0.23
Nodes (6): base_url(), configured(), env_values(), request(), server_config(), 7. Bảng lỗi chung có thể gặp (ngoài các bảng ở từng giai đoạn)

### Community 167 - ".handle_message"
Cohesion: 0.12
Nodes (3): Job, test_bare_tag_reads_quoted_message(), test_tagging_personal_account_answers_and_strips_tag()

### Community 168 - "speckit-clarify/SKILL.md"
Cohesion: 0.29
Nodes (6): Completion Report, Done When, Mandatory Post-Execution Hooks, Outline, Pre-Execution Checks, User Input

### Community 170 - "speckit-implement/SKILL.md"
Cohesion: 0.29
Nodes (6): Completion Report, Done When, Mandatory Post-Execution Hooks, Outline, Pre-Execution Checks, User Input

### Community 171 - "speckit-constitution/SKILL.md"
Cohesion: 0.33
Nodes (5): Outline, Post-Execution Checks, Pre-Execution Checks, Scope Guard, User Input

### Community 172 - "experience.py"
Cohesion: 0.06
Nodes (22): clip_words(), add_errors(), around_quote(), batches(), build_explain_prompt(), build_prompt(), build_verify_prompt(), Candidate (+14 more)

### Community 173 - "[CHECKLIST TYPE] Checklist: [FEATURE NAME]"
Cohesion: 0.40
Nodes (4): [Category 1], [Category 2], [CHECKLIST TYPE] Checklist: [FEATURE NAME], Notes

### Community 174 - "Model keys"
Cohesion: 0.50
Nodes (3): cloudflare-main, gemini-main, Model keys

### Community 175 - "test_model_calls.py"
Cohesion: 0.31
Nodes (8): catalog(), test_bad_entries_are_skipped_with_a_warning_and_never_print_secrets(), test_catalog_reloads_when_the_file_changes(), test_entries_for_the_admin_page_hold_no_secret_values(), test_gemini_provider_keeps_one_client_per_key_and_renews_it_when_the_key_changes(), test_key_with_unset_variable_is_unusable_and_warns_once(), test_model_in_two_keys_uses_the_first(), test_resolve_gives_key_provider_and_extra_variables()

### Community 177 - "remote_server.py"
Cohesion: 0.13
Nodes (21): blocked(), call_sync(), _check_status(), _client(), configured(), download_sync(), _explain(), json_request() (+13 more)

### Community 178 - "check_secrets.py"
Cohesion: 0.43
Nodes (4): check_dir(), check_exe(), main(), secrets_from_env()

### Community 179 - "test_zalo_qr_login_saves_session_and_enables_personal"
Cohesion: 0.50
Nodes (3): test_zalo_qr_login_saves_session_and_enables_personal(), report(), run()

### Community 180 - "test_personal_media.py"
Cohesion: 0.29
Nodes (8): make(), test_link_card_becomes_text(), test_media_without_url_is_not_media(), test_photo_keeps_url_and_caption(), test_sticker_file_and_unknown_are_not_media(), test_voice_and_video(), test_load_session_reads_qr_file_and_manual_cookies(), test_require_personal_needs_qr_session()

### Community 181 - "AgentProfile"
Cohesion: 0.16
Nodes (11): AgentProfile, AgentRegistry, default_soul(), _line(), _parse(), RegistryError, _strings(), test_confusing_names_are_refused() (+3 more)

### Community 182 - "ConfigError"
Cohesion: 0.10
Nodes (18): load_session(), _bool(), ConfigError, _csv(), _int(), read_settings(), clean_value(), FieldSpec (+10 more)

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
Cohesion: 0.17
Nodes (27): owner(), said(), test_a_model_error_rests_the_room_instead_of_hammering(), test_a_quiet_room_costs_nothing(), test_a_restart_keeps_todays_tokens_and_answers_a_fresh_owner_message(), test_an_agent_may_stay_silent_and_never_speaks_for_others(), test_ask_answers_at_once_and_stays_out_of_the_group_context(), test_clearing_forgets_context_and_waiting_turns() (+19 more)

### Community 189 - "test_tavily.py"
Cohesion: 0.23
Nodes (6): fresh_config(), serve(), test_tavily_errors(), test_tavily_network_error(), test_tavily_sends_bearer_key_and_parses_results(), test_tavily_without_answer_has_no_answer_key()

### Community 190 - "Any"
Cohesion: 0.18
Nodes (4): _clean_map(), _clean_teams(), memory_line(), test_tool_reads_only_own_chat_and_filters_keyword()

### Community 192 - "test_bot_split.py"
Cohesion: 0.36
Nodes (6): send(), test_failed_part_stops_and_keeps_the_rest(), flaky(), test_multiline_reply_goes_as_separate_messages(), test_reply_split_off_sends_one_message(), test_two_sends_to_one_chat_do_not_interleave()

### Community 193 - "test_memorydata.py"
Cohesion: 0.44
Nodes (9): lines(), send(), test_bot_keeps_old_file_when_summary_fails_then_gives_up(), test_bot_summarizes_old_day_after_first_message(), test_bot_without_old_file_or_with_zero_words_does_not_call_ai(), test_every_message_logged_but_only_passed_ones_reach_session(), test_not_allowed_chat_is_not_logged(), test_summary_input_is_capped() (+1 more)

### Community 194 - "chat_room.py"
Cohesion: 0.16
Nodes (5): lines(), Plan, RoomCoordinator, call_kind(), strip_name_prefix()

### Community 195 - "ChatRoom"
Cohesion: 0.09
Nodes (10): to_plain_text(), now_vn(), today_vn(), trace_message(), ChatRoom, call(), PendingTurn, RoomSettings (+2 more)

### Community 196 - "test_city_skeleton.py"
Cohesion: 0.18
Nodes (4): folders(), test_every_zone_has_its_agreed_buildings(), test_four_zones_exactly(), test_lobby_dispatch_imports()

### Community 197 - "room_settings.py"
Cohesion: 0.33
Nodes (4): write_room_settings(), load(), parse(), save()

### Community 198 - "test_self_review.py"
Cohesion: 0.13
Nodes (17): reviewer(), row(), say(), test_adapt_reads_every_new_message_in_batches_and_waits_for_budget(), test_adapt_runs_silently_on_schedule_and_reads_only_new_messages(), test_command_after_bot_tag_is_recognised(), test_errors_that_do_not_match_the_chat_are_dropped(), test_evaluate_filter_uses_decisions_and_own_workspace() (+9 more)

### Community 199 - "glossary_terms.py"
Cohesion: 0.25
Nodes (5): MemoryError_, configure(), _from_message(), _remember(), _words()

### Community 200 - "agents_api.py"
Cohesion: 0.08
Nodes (17): called_agents(), _fields(), register(), clear_room(), create_agent(), delete_agent(), list_agents(), post_message() (+9 more)

### Community 201 - "Kế hoạch: Server Bot Zalo chạy Agent (AI)"
Cohesion: 0.12
Nodes (16): 0. Quyết định đã chốt, 10. Tiến độ, 1. Chọn kênh Zalo, 1a. Zalo Bot Platform: các sự kiện đã xác minh, 2. Kiến trúc, 3. Công nghệ, 3a. Nhận tin khi chạy local, chưa có domain, 3b. Chạy 24/7 khi chưa có VPS (+8 more)

### Community 202 - "message_handler.py"
Cohesion: 0.11
Nodes (20): RateLimiter, fetch_document(), fetch_attachment(), Limits, MediaError, MediaFile, pick_mime(), sniff_mime() (+12 more)

### Community 203 - "Giao diện quản lý web (127.0.0.1:8081)"
Cohesion: 0.20
Nodes (10): Giao diện quản lý web (127.0.0.1:8081), Tool tự viết (custom_tools), Gemini agent, Đăng nhập Google trang quản lý (ADMIN_EMAIL), Memorydata và Session, Bộ lọc tin nhóm, settings.env, userdata (config, data, system) (+2 more)

### Community 204 - "_gemini"
Cohesion: 0.29
Nodes (7): _gemini(), _Ok, test_classify_drops_thinking_when_model_rejects_it(), generate_content(), test_classify_leaves_room_for_thinking_and_reports_truncated_json(), test_classify_retries_once_on_timeout_then_reports_clearly(), generate_content()

### Community 205 - "test_agents_api.py"
Cohesion: 0.13
Nodes (8): AdminContext, client(), env_path(), test_bad_requests(), test_private_tasks_follow_the_history_switch(), test_state_of_a_stopped_bot_or_an_old_day_is_not_shown_as_live(), test_the_room_has_a_name_on_the_trace_page(), web()

### Community 206 - "path_guard.py"
Cohesion: 0.43
Nodes (3): Actor, check_access(), _inside()

### Community 207 - "AdminSessions"
Cohesion: 0.29
Nodes (4): 3. PyloS, P2. Đăng nhập Google riêng của PyloS, P3. Giao diện PyloS: vàng sáng + đen khối, AdminSessions

### Community 208 - "trace_chat"
Cohesion: 0.13
Nodes (16): is_trace_path(), read_day(), read_system(), trace_chat(), trace_day(), trace_days_of(), trace_name(), trace_detail() (+8 more)

### Community 209 - "12. Kế hoạch: file .exe mở giao diện quản lý bot (Windows)"
Cohesion: 0.17
Nodes (12): 12.10 Cần bạn xác nhận trước khi làm, 12.11 Tiến độ (2026-10-22), 12.1 Mục tiêu, 12.2 Chọn cách làm, 12.3 Kiến trúc, 12.4 Biểu tượng khay (system tray), 12.5 Những chỗ trong code hiện tại phải sửa để đóng gói được, 12.6 Đóng gói (+4 more)

### Community 210 - "create_app"
Cohesion: 0.33
Nodes (3): create_app(), webhook(), test_webhook_checks_secret_and_forwards_payload()

### Community 211 - "make_icon"
Cohesion: 0.22
Nodes (3): make_icon(), write_ico(), test_icons()

### Community 212 - "test_filter_apartment.py"
Cohesion: 0.24
Nodes (7): FakeAgent, ask(), CapturingAgent, msg(), test_filter_uses_apartment_instructions_else_default(), test_reads_every_doc_skips_hidden_and_comments(), test_single_doc_is_used_as_is_and_missing_workspace_is_empty()

### Community 215 - "RoomAgent"
Cohesion: 0.25
Nodes (3): agent(), room(), RoomAgent

### Community 218 - "COORDINATOR.md"
Cohesion: 0.40
Nodes (4): Output (strict), TASK: called, TASK: owner, TASK: small_talk

### Community 221 - "Khoa"
Cohesion: 0.50
Nodes (3): How I talk, How I work, Khoa

### Community 222 - "Mira"
Cohesion: 0.50
Nodes (3): How I talk, How I work, Mira

## Knowledge Gaps
- **10 isolated node(s):** `zalo-assistant-bot`, `gateway (bot chạy nền)`, `Chạy 24/7 bằng Task Scheduler`, `Tool tự viết (custom_tools)`, `Đăng nhập Google trang quản lý (ADMIN_EMAIL)` (+5 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1354 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **73 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `Settings` to `handover_job.py`, `test_admin.py`, `InstanceLock`, `MessageFilter`, `Settings`, `Desktop`, `JsonObjectFile`, `create_app`, `test_media_fetch.py`, `message_filter.py`, `PersonalZalo`, `test_paths.py`, `auto_update.py`, `ZaloClient`, `remote_server.py`, `command_line.py`, `AgentProfile`, `ConfigError`, `Bot`, `test_handover.py`, `test_vps_supervisor.py`, `os`, `chat_room.py`, `json`, `test_google_login.py`, `room_settings.py`, `web_reader.py`, `agents_api.py`, `message_handler.py`, `admin_web_server.py`, `test_agents_api.py`, `trace_chat`, `11. Kế hoạch: giao diện quản lý bot (web dashboard)`?**
  _High betweenness centrality (0.075) - this node is a cross-community bridge._
- **Are the 93 inferred relationships involving `Settings` (e.g. with `_admin()` and `_build_agent()`) actually correct?**
  _`Settings` has 93 INFERRED edges - model-reasoned connections that need verification._
- **What connects `zalo-assistant-bot`, `gateway (bot chạy nền)`, `Chạy 24/7 bằng Task Scheduler` to the rest of the system?**
  _10 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `JsonLinesFile` be split into smaller, more focused modules?**
  _Cohesion score 0.09982174688057041 - nodes in this community are weakly interconnected._
- **Why does `now_ms()` connect `Settings` to `JsonLinesFile`, `event`, `InstanceLock`, `ToolContext`, `Settings`, `Envelope`, `HistoryStore`, `qr_login.py`, `JsonObjectFile`, `create_app`, `test_media_fetch.py`, `test_conversation.py`, `test_documents_flow.py`, `PersonalZalo`, `message_filter.py`, `.handle_message`, `GroupStore`, `experience.py`, `remote_server.py`, `command_line.py`, `push`, `StateStore`, `MemoryDataStore`, `Bot`, `call_trace.py`, `Any`, `test_filter.py`, `chat_room.py`, `test_self_review.py`, `agents_api.py`, `message_handler.py`, `admin_web_server.py`, `test_filter_apartment.py`?**
  _High betweenness centrality (0.040) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `create_app()` (e.g. with `ConfigError` and `Settings`) actually correct?**
  _`create_app()` has 15 INFERRED edges - model-reasoned connections that need verification._
- **Should `handover_job.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12012012012012012 - nodes in this community are weakly interconnected._