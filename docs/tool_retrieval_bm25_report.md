# PLE Tool Retrieval BM25 原型评测报告

> 本报告由 `python scripts/evaluate_tool_retrieval.py` 自动生成。
> 评测只验证 BM25 初步检索，不包含 LLM 重排、工具加载或任务执行。

## 1. 测试范围

- Python 工具数量：126
- 任务样本数量：29
- 检索算法：Haystack BM25L 方程适配版（k1=1.5, b=0.75, delta=0.5）
- 运行时 `ToolRetriever.search()` 默认 Top-K：10；本次评测额外取 Top 20，以同时计算 Recall/HitRate@5、@10、@20。
- 不使用 Embedding、GPU、外部 BM25 包或额外 LLM 调用。
- 原始查询：每个任务卡片的标题 + 摘要。
- Discovery 查询：人工编写的精简工程关键词，用于模拟主 LLM 将任务意图转成工具搜索词；不是实际模型调用结果。

### 标签说明

每个任务的 `expected_tools` 是根据任务标题/摘要与当前工具说明人工整理的**候选能力标签**，不是比赛运行轨迹，也不是经裁判验证的唯一正确工具集。因此指标用于比较两种索引文本构造方式，不应解释为正式任务成功率。

## 2. 汇总指标

| 指标 | 原始查询 / 基线 | 原始查询 / 增强 | Discovery 查询 / 基线 | Discovery 查询 / 增强 |
|---|---:|---:|---:|---:|
| Recall@5 | 52.8% | 52.7% | 96.4% | 95.7% |
| Recall@10 | 72.6% | 70.7% | 100.0% | 100.0% |
| Recall@20 | 75.2% | 82.2% | 100.0% | 100.0% |
| Precision@5 | 30.3% | 31.0% | 59.3% | 58.6% |
| Precision@10 | 21.7% | 21.0% | 31.0% | 31.0% |
| HitRate@5 | 82.8% | 93.1% | 100.0% | 100.0% |
| HitRate@10 | 96.6% | 96.6% | 100.0% | 100.0% |
| HitRate@20 | 96.6% | 96.6% | 100.0% | 100.0% |
| MRR@10 | 62.6% | 76.6% | 100.0% | 100.0% |
| 平均检索耗时 | 0.283 ms | 0.387 ms | 0.157 ms | 0.247 ms |
| P95 检索耗时 | 0.345 ms | 0.475 ms | 0.223 ms | 0.354 ms |

## 3. 索引构建耗时

- 名称 + 描述：4.038 ms
- 增强索引：17.589 ms

## 4. 逐任务结果

| 任务 | 参考工具标签 | 基线 Top 5 | 增强 Top 5 |
|---|---|---|---|
| `data-hall-mep-routing` | check_mep_clearances, check_rectilinear_network_3d, route_rectilinear_3d, write_ifc_extrusion_script | check_rectilinear_network_3d, write_ifc_extrusion_script, route_rectilinear_3d, check_mep_clearances, create_ifc_site_model | check_rectilinear_network_3d, write_ifc_extrusion_script, check_mep_clearances, route_rectilinear_3d, rank_equipment_offsets |
| `fire-test-validation-memo` | calculate_validation_error, audit_test_matrix | calculate_validation_error, write_ifc_extrusion_script, audit_test_matrix, check_frontage_canopy, check_wall_footing_stability | calculate_validation_error, audit_test_matrix, write_csv_rows, assess_les_resolution, check_fill_compaction |
| `data-hall-mep-routing-offset` | check_mep_clearances, check_rectilinear_network_3d, route_rectilinear_3d, write_ifc_extrusion_script | check_rectilinear_network_3d, route_rectilinear_3d, write_ifc_extrusion_script, create_ifc_site_model, check_mep_clearances | check_mep_clearances, route_rectilinear_3d, check_rectilinear_network_3d, write_ifc_extrusion_script, route_planar_path |
| `eor-review-corrections` | read_docx_blocks, edit_docx_template, calculate_issue_cost, trace_dependency_impact | edit_docx_template, match_image_symbols, create_docx, read_docx_blocks, calculate_issue_cost | edit_docx_template, calculate_issue_cost, write_dxf_schedule, read_docx_blocks, write_spec_docx |
| `foundation-strategy` | calculate_footing_bearing, calculate_layered_footing_settlement, calculate_footing_quantities, optimize_foundation_program | optimize_foundation_program, calculate_footing_quantities, calculate_layered_footing_settlement, calculate_footing_bearing, audit_roof_deck_zones | optimize_foundation_program, calculate_footing_quantities, check_footing_rc_section, calculate_layered_footing_settlement, check_independent_wall_panels |
| `landscape-sheet-revision` | compare_landscape_water_demand | compare_landscape_water_demand, check_frontage_canopy, read_spec_guide, simulate_heat_rejection, screen_shoring_options | compare_landscape_water_demand, check_frontage_canopy, simulate_heat_rejection, read_spec_guide, read_xml_records |
| `data-center-site-model` | check_site_layout, create_ifc_site_model, write_ifc_extrusion_script | create_ifc_site_model, check_site_layout, write_ifc_extrusion_script, check_rectilinear_network_3d, calculate_room_photometry | create_ifc_site_model, check_site_layout, write_ifc_extrusion_script, query_ifc_entities, route_planar_path |
| `engineers-estimate-check` | reconcile_estimate_items, calculate_construction_rollup, summarize_reach_lengths, calculate_assembly_bom | calculate_construction_rollup, summarize_reach_lengths, reconcile_estimate_items, calculate_assembly_bom, screen_shoring_options | calculate_construction_rollup, reconcile_estimate_items, summarize_reach_lengths, calculate_life_cycle_cost, screen_shoring_options |
| `footing-settlement-verification` | calculate_layered_footing_settlement, calculate_primary_settlement, calculate_strain_settlement, summarize_settlement_monitoring | calculate_layered_footing_settlement, calculate_primary_settlement, summarize_settlement_monitoring, estimate_consolidation_time, integrate_layered_wall_pressure | calculate_layered_footing_settlement, summarize_settlement_monitoring, calculate_footing_bearing, calculate_primary_settlement, calculate_strain_settlement |
| `solar-supplemental-review` | reconcile_feeder_capacity, evaluate_feeder_options, audit_interval_load_window | reconcile_feeder_capacity, evaluate_feeder_options, screen_cable_candidates, audit_interval_load_window, check_generator_steps | reconcile_feeder_capacity, evaluate_feeder_options, calculate_cable_heat_balance, screen_cable_candidates, audit_interval_load_window |
| `solar-witness-test-package` | audit_test_matrix | audit_test_matrix, check_fill_lift_coverage, check_fill_compaction, calculate_validation_error, check_pv_string_design | audit_test_matrix, check_fill_lift_coverage, check_fill_compaction, check_tieback_bond_geometry, trace_dependency_impact |
| `frame-extension-method` | screen_crane_positions, screen_scaffold_options, screen_shoring_options | screen_shoring_options, screen_crane_positions, screen_scaffold_options, route_planar_path, calculate_duct_mutual_heating | screen_shoring_options, screen_crane_positions, screen_scaffold_options, calculate_footing_quantities, create_ifc_site_model |
| `fire-solve-convergence` | compare_foam_dictionaries, compare_les_ambient_basis, project_solver_wallclock | compare_foam_dictionaries, project_solver_wallclock, compare_les_ambient_basis, write_ifc_extrusion_script, check_confined_base_heave | compare_foam_dictionaries, project_solver_wallclock, derive_plume_time_controls, compare_les_ambient_basis, check_confined_base_heave |
| `les-mesh-resolution` | assess_les_resolution, compare_les_ambient_basis | assess_les_resolution, compare_les_ambient_basis, derive_plume_time_controls, audit_interval_load_window, map_roof_load_cells | assess_les_resolution, compare_les_ambient_basis, derive_plume_time_controls, calculate_validation_error, solve_structured_diaphragm |
| `mv-conveyance-study` | calculate_cable_pull, screen_cable_candidates, optimize_cable_program, calculate_cable_heat_balance | screen_cable_candidates, calculate_cable_heat_balance, optimize_cable_program, integrate_layered_wall_pressure, calculate_cable_pull | calculate_cable_pull, screen_cable_candidates, evaluate_feeder_options, calculate_cable_heat_balance, calculate_duct_mutual_heating |
| `data-hall-device-takeoff` | calculate_assembly_bom, match_image_symbols | calculate_assembly_bom, optimize_cable_program, match_image_symbols, screen_shoring_options, summarize_reach_lengths | calculate_assembly_bom, match_image_symbols, locate_plan_points, summarize_reach_lengths, screen_shoring_options |
| `division-26-specifications` | read_spec_guide, write_spec_docx, search_pdf_text | search_pdf_text, write_spec_docx, search_xlsx_cells, read_pdf_text_positions, read_pdf_pages | write_spec_docx, search_pdf_text, read_spec_guide, search_xlsx_cells, read_pdf_text_positions |
| `heat-rejection-life-cycle-cost` | describe_heat_rejection_model, simulate_heat_rejection, calculate_life_cycle_cost, build_weather_scenarios | simulate_heat_rejection, calculate_life_cycle_cost, describe_heat_rejection_model, build_weather_scenarios, check_confined_base_heave | simulate_heat_rejection, describe_heat_rejection_model, calculate_life_cycle_cost, build_weather_scenarios, check_cooling_water_cycles |
| `cooling-water-flush-plan` | calculate_pipe_hydraulics, check_cooling_water_cycles | check_cooling_water_cycles, check_weir_capacity, simulate_heat_rejection, calculate_pipe_hydraulics, calculate_open_channel | check_cooling_water_cycles, calculate_pipe_hydraulics, calculate_open_channel, simulate_heat_rejection, check_weir_capacity |
| `wind-diaphragm-shear` | analyze_shear_diaphragm, calculate_flexible_diaphragm_beam, analyze_membrane_diaphragm | calculate_flexible_diaphragm_beam, analyze_membrane_diaphragm, condense_precast_wall_segments, analyze_shear_diaphragm, calculate_wind_patch_transfer | analyze_membrane_diaphragm, calculate_flexible_diaphragm_beam, check_independent_wall_panels, condense_precast_wall_segments, analyze_shear_diaphragm |
| `seismic-diaphragm-shear` | analyze_shear_diaphragm, calculate_flexible_diaphragm_beam, analyze_membrane_diaphragm, solve_structured_diaphragm | calculate_flexible_diaphragm_beam, analyze_membrane_diaphragm, analyze_shear_diaphragm, solve_structured_diaphragm, check_independent_wall_panels | calculate_flexible_diaphragm_beam, analyze_membrane_diaphragm, analyze_shear_diaphragm, condense_precast_wall_segments, check_independent_wall_panels |
| `roof-deck-design` | map_roof_load_cells, screen_roof_deck_options, audit_roof_deck_zones | audit_roof_deck_zones, screen_roof_deck_options, map_roof_load_cells, check_wall_footing_stability, check_tieback_bond_geometry | screen_roof_deck_options, audit_roof_deck_zones, map_roof_load_cells, solve_structured_diaphragm, check_independent_wall_panels |
| `fill-compaction-acceptance` | check_fill_compaction, check_fill_lift_coverage, audit_test_matrix | check_fill_compaction, check_fill_lift_coverage, calculate_validation_error, compare_les_ambient_basis, audit_test_matrix | check_fill_compaction, check_fill_lift_coverage, derive_plume_time_controls, audit_test_matrix, calculate_pipe_hydraulics |
| `shoring-design-verification` | integrate_layered_wall_pressure, check_anchored_wall_toe, check_tieback_bond_geometry, check_confined_base_heave, screen_shoring_options | check_anchored_wall_toe, check_tieback_bond_geometry, check_confined_base_heave, integrate_layered_wall_pressure, condense_precast_wall_segments | check_tieback_bond_geometry, integrate_layered_wall_pressure, check_anchored_wall_toe, check_confined_base_heave, screen_shoring_options |
| `emergency-spillway-check` | check_weir_capacity, calculate_stage_storage, check_hydrograph_storage, calculate_open_channel | check_weir_capacity, check_hydrograph_storage, calculate_stage_storage, calculate_open_channel, reconcile_feeder_capacity | check_weir_capacity, check_hydrograph_storage, calculate_stage_storage, calculate_open_channel, solve_structured_diaphragm |
| `pre-application-capacity-response` | reconcile_feeder_capacity, audit_interval_load_window | reconcile_feeder_capacity, audit_interval_load_window, screen_crane_positions, condense_precast_wall_segments, screen_shoring_options | reconcile_feeder_capacity, audit_interval_load_window, screen_scaffold_options, screen_crane_positions, check_anchored_wall_toe |
| `permission-to-operate-memo` | check_pv_string_design, audit_test_matrix, audit_catalog_membership | check_pv_string_design, audit_catalog_membership, audit_test_matrix, check_fill_lift_coverage, solve_structured_diaphragm | check_pv_string_design, audit_catalog_membership, calculate_cable_heat_balance, audit_test_matrix, check_fill_lift_coverage |
| `backfeed-energization-reply` | reconcile_feeder_capacity, audit_interval_load_window | reconcile_feeder_capacity, audit_interval_load_window, check_generator_steps, evaluate_feeder_options, calculate_footing_bearing | reconcile_feeder_capacity, audit_interval_load_window, calculate_cable_heat_balance, screen_scaffold_options, check_hydrograph_storage |
| `lv-cable-sizing` | screen_cable_candidates, calculate_cable_heat_balance, calculate_duct_mutual_heating, evaluate_feeder_options | screen_cable_candidates, calculate_cable_heat_balance, evaluate_feeder_options, calculate_duct_mutual_heating, optimize_cable_program | calculate_cable_heat_balance, screen_cable_candidates, evaluate_feeder_options, calculate_duct_mutual_heating, optimize_cable_program |

## 5. 结果解释与限制

1. 名称 + 描述模式用于复现 Haystack SearchableToolset 当前构建索引时的文本字段；其源码使用 `tool.name + tool.description`。
2. 增强模式额外加入模块名，以及 JSON Schema 中的嵌套参数名称和参数描述；不把完整 JSON Schema 送入索引。
3. BM25 分数是排序分数，不是概率或置信度；不能直接用固定分数阈值决定是否自动加载。
4. 原始查询直接使用任务标题和摘要；Discovery 查询由人工改写成精简工程关键词，用来模拟 LLM 搜索词。两者都不是实际模型调用。
5. Discovery 查询由人工根据任务意图改写，用来模拟 LLM 产生专业搜索词；它不是实际 LLM 生成结果，也不能据此推断模型 query planning 的成功率。
6. 目前没有 LLM 重排评测，也没有比赛运行轨迹作为工具选择真值。下一轮应以真实工具调用轨迹修订标签，再比较 BM25 Top-K 与主 LLM 重排。
7. 中文分词采用轻量字符 unigram/bigram，不是专业中文分词器；当前工具描述和任务卡片以英文为主。

## 6. 复现命令

```bash
python scripts/evaluate_tool_retrieval.py --output docs/tool_retrieval_bm25_report.md
python -m pytest -q tests/test_tool_retrieval.py
```
