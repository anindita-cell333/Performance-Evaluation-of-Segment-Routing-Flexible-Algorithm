"""Build 13-slide PowerPoint deck (slides/presentation.pptx) from real CSVs and figures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from PIL import Image as PILImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

NAVY = RGBColor(0x0B, 0x25, 0x45)
BLUE = RGBColor(0x00, 0x72, 0xB2)
ORANGE = RGBColor(0xD5, 0x5E, 0x00)
GREEN = RGBColor(0x00, 0x9E, 0x73)
DARK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x4B, 0x55, 0x63)
LIGHT_BG = RGBColor(0xF3, 0xF6, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _add_notes(slide: Any, text: str) -> None:
    """Attach speaker notes to ``slide``."""
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = text


def _add_header(slide: Any, title: str, subtitle: str = "") -> None:
    """Add consistent top banner and accent bar to content slides."""
    bar = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(0.95))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(12.2), Inches(0.68))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = "Calibri"
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = WHITE

    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.name = "Calibri"
        p2.font.size = Pt(12)
        p2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)


def _add_bullets(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    bullets: list[tuple[str, str]],
    font_size: int = 16,
) -> None:
    """Add clean formatted bullets ``(bold_lead, body_text)`` without text crowding."""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for idx, (lead, body) in enumerate(bullets):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(10)
        r1 = p.add_run()
        r1.text = f"• {lead}: " if lead else "• "
        r1.font.name = "Calibri"
        r1.font.size = Pt(font_size)
        r1.font.bold = True
        r1.font.color.rgb = NAVY

        r2 = p.add_run()
        r2.text = body
        r2.font.name = "Calibri"
        r2.font.size = Pt(font_size)
        r2.font.color.rgb = DARK


def _add_picture_fit(
    slide: Any, img_path: Path, left: float, top: float, max_w: float, max_h: float
) -> None:
    """Insert an image preserving aspect ratio inside ``(max_w, max_h)`` inches."""
    with PILImage.open(img_path) as im:
        w_px, h_px = im.size
    aspect = h_px / float(w_px)
    w = max_w
    h = w * aspect
    if h > max_h:
        h = max_h
        w = h / aspect
    x_centered = left + (max_w - w) / 2.0
    slide.shapes.add_picture(str(img_path), Inches(x_centered), Inches(top), width=Inches(w), height=Inches(h))


def build_slides(
    figures_dir: str | Path = "figures",
    report_dir: str | Path = "report",
    slides_dir: str | Path = "slides",
) -> Path:
    """Generate ``slides/presentation.pptx`` (13 slides with speaker notes).

    Args:
        figures_dir: Directory containing F1-F9 PNG figures.
        report_dir: Directory containing ``meta.yaml`` and ``report_metrics.json``.
        slides_dir: Output directory for ``presentation.pptx``.

    Returns:
        Path to the created ``presentation.pptx``.

    Complexity:
        O(1).
    """
    fig_dir = Path(figures_dir)
    rep_dir = Path(report_dir)
    sl_dir = Path(slides_dir)
    sl_dir.mkdir(parents=True, exist_ok=True)

    meta = yaml.safe_load((rep_dir / "meta.yaml").read_text(encoding="utf-8"))
    m = json.loads((rep_dir / "report_metrics.json").read_text(encoding="utf-8"))

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 1: Title
    s1 = prs.slides.add_slide(blank)
    bg = s1.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.9), Inches(1.7), Inches(11.5), Inches(3.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = meta["title"]
    p.font.name = "Calibri"
    p.font.size = Pt(36)
    p.font.bold = True
    p.font.color.rgb = WHITE
    p.alignment = PP_ALIGN.LEFT

    p2 = tf.add_paragraph()
    p2.text = f"\n{meta['course']} | {meta['institution']} | {meta['date']}"
    p2.font.name = "Calibri"
    p2.font.size = Pt(18)
    p2.font.color.rgb = RGBColor(0x93, 0xC5, 0xFD)

    authors_txt = "  •  ".join(f"{a['name']} ({a['id']})" for a in meta["authors"])
    tb2 = s1.shapes.add_textbox(Inches(0.9), Inches(5.3), Inches(11.5), Inches(1.4))
    tf2 = tb2.text_frame
    tf2.word_wrap = True
    pa = tf2.paragraphs[0]
    pa.text = authors_txt
    pa.font.name = "Calibri"
    pa.font.size = Pt(16)
    pa.font.color.rgb = WHITE
    pg = tf2.add_paragraph()
    pg.text = f"GitHub: {meta['github_url']}"
    pg.font.name = "Calibri"
    pg.font.size = Pt(13)
    pg.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)
    _add_notes(
        s1,
        "TALK SCRIPT (~30s): Good morning/afternoon. Today we present our CSE705 project evaluating "
        "Segment Routing Flexible Algorithm (Flex-Algo, RFC 9350). We built an independent Python "
        "simulator to quantify the trade-off between path latency, reachability under partial deployment "
        "and colour constraints, and router LFIB/SPF overhead.",
    )

    # Slide 2: Problem & Motivation
    s2 = prs.slides.add_slide(blank)
    _add_header(s2, "1. Problem & Motivation", "Why Default IGP Routing and Explicit SR-TE Stacks Fall Short")
    _add_bullets(
        s2,
        0.7,
        1.35,
        11.9,
        5.5,
        [
            ("Single-Metric IGP Limitation", "Default Algorithm 0 optimizes administrative IGP cost, not propagation delay or link-risk avoidance."),
            ("Explicit SR-TE Stack Overhead", "Forcing custom paths with Algo-0 Node/Adj SIDs creates deep label stacks that can exceed hardware MSD."),
            ("Flex-Algo Solution (RFC 9350)", "Computes separate metric/constraint topologies identified by one Prefix-SID per router per algorithm."),
            ("Open Engineering Questions", "How much delay does Flex-Algo save? How badly do exclusions & partial deployment partition it? What does router state cost?"),
        ],
        font_size=18,
    )
    _add_notes(
        s2,
        "TALK SCRIPT (~45s): Default IGP routing (Algorithm 0) treats all traffic identically along "
        "shortest IGP-cost paths. While SR-TE can encode strict paths with label stacks, hardware MSD "
        "limits stack depth. Flex-Algo solves this by encoding an entire intent—like 'min-delay avoiding "
        "red links'—into one Prefix-SID, at the cost of extra SPF runs, LFIB entries, and potential partitioning.",
    )

    # Slide 3: Flex-Algo Principle
    s3 = prs.slides.add_slide(blank)
    _add_header(s3, "2. Flex-Algo Principle (RFC 9350)", "Per-Algorithm Topology Pruning, SPF, and SRGB Label Allocation")
    _add_bullets(
        s3,
        0.6,
        1.35,
        5.5,
        5.5,
        [
            ("FAD Definition", "Algorithm ID (128-255), metric (IGP cost or delay), and exclude-any link colours."),
            ("Two-Step Pruning", "Drop routers not supporting algo k AND drop links with excluded colours."),
            ("Independent SPF", "Surviving routers run Dijkstra on the pruned graph and install algo-k Prefix-SIDs."),
            ("SRGB Addressing", "Prefix-SID = 16000 + offset(a)*N + router_id; unsupported nodes hold zero algo-k state."),
        ],
        font_size=16,
    )
    _add_picture_fit(s3, fig_dir / "fig1_example_topology.png", 6.25, 1.25, 6.6, 5.7)
    _add_notes(
        s3,
        "TALK SCRIPT (~45s): On the right is an actual output from our simulator (N=20, 15% red/blue links, "
        "75% Algo-128 support). Grey X nodes do not support Algo 128 and are pruned out along with red dashed "
        "links. For pair 15->16, Algo 128 cuts delay from 46.1 ms to 26.0 ms using one label.",
    )

    # Slide 4: Model & Assumptions
    s4 = prs.slides.add_slide(blank)
    _add_header(s4, "3. Network Model & Assumptions", "Waxman Geometric Topologies and Realistic Cost/Delay Decoupling")
    _add_bullets(
        s4,
        0.7,
        1.35,
        11.9,
        5.6,
        [
            ("Topology", "Connected Waxman graphs on [0,1]^2 (N=20 baseline, spanning tree first + Waxman edges, avg degree 3.80, verified via own BFS)."),
            ("Link Metrics", "IGP cost ~ UniformInt(1, 50); delay ~ scaled Euclidean propagation (1-20 ms) x jitter [0.65, 1.55]."),
            ("Link Colouring", "For strictness x%, disjoint round(x%|E|) links coloured 'red' and round(x%|E|) 'blue'."),
            ("Algorithms (FADs)", "Algo 0 (IGP, none); 128 (Delay, excl red); 129 (IGP, excl red); 130 (Delay, excl blue); 131 (IGP, excl blue)."),
            ("LFIB & SPF Accounting", "Primary LFIB = remote reachable Prefix-SIDs across supported algos; Total adds Adj-SIDs (3.80). SPF counted per run."),
        ],
        font_size=16,
    )
    _add_notes(
        s4,
        "TALK SCRIPT (~45s): Key modeling point: IGP costs and link delays are decoupled so least-cost paths "
        "are not automatically least-delay paths. We also state our exact LFIB convention: primary LFIB counts "
        "remote reachable Prefix-SIDs (excluding self and unreachable nodes), and Total LFIB adds local Adjacency-SIDs.",
    )

    # Slide 5: Algorithm & NetworkX Compliance
    s5 = prs.slides.add_slide(blank)
    _add_header(s5, "4. Simulator Architecture & Pruning Flow", "Strict Compliance with the NetworkX Rule")
    _add_bullets(
        s5,
        0.7,
        1.35,
        11.9,
        5.6,
        [
            ("Step 1 (topology.py, fad.py)", "Generate connected graph (own BFS), assign attributes/colours, register FADs."),
            ("Step 2 (pruning.py)", "Pure-Python filtering removes unsupported routers and excluded-colour edges; BFS finds components."),
            ("Step 3 (spf.py — ONLY nx import)", "Build subgraph from pruned edge list; call nx.single_source_dijkstra; deterministic lowest-next-hop tie-break."),
            ("Step 4 (sid.py, state.py, metrics.py)", "Allocate SRGB labels, count LFIB/SPF runs, compute delay reduction & dual reachability denominators."),
            ("Cross-Check Verification", "Independent brute-force Bellman-Ford oracle verified 30+ random paths and 3 routers' LFIB counts."),
        ],
        font_size=16,
    )
    _add_notes(
        s5,
        "TALK SCRIPT (~40s): To obey project rules strictly, NetworkX is imported ONLY in spf.py for "
        "single_source_dijkstra on the already-pruned subgraph. Everything else—BFS connectivity, pruning, "
        "tie-breaking, SID allocation, and LFIB/SPF accounting—is our own code, verified against Bellman-Ford.",
    )

    # Slide 6: Experiment Design & Validation
    s6 = prs.slides.add_slide(blank)
    _add_header(s6, "5. Experiment Design & 6-Node Validation", "One-Factor-At-a-Time Sweeps & Hand-Checkable Baseline")
    _add_bullets(
        s6,
        0.7,
        1.35,
        11.9,
        5.6,
        [
            ("Independent Sweeps (n=15 seeds)", "(1) #Flex-Algos {1, 2, 4}; (2) Exclusion {5%, 15%, 30%}; (3) Support {50%, 75%, 100%} (+ finer points & heatmap)."),
            ("Baseline Fixed Settings", "N=20 routers, #Flex-Algos=2 (128, 129 + Algo 0), excluded=15%, support=100%, master seed=20260705."),
            ("Error Bars & Statistics", "All plots report mean +/- 95% Student-t confidence interval (df=14); raw & summary CSVs auto-populate report."),
            ("6-Node Hand Validation (0->3)", f"Algo 0: {m['val_0_path']} ({m['val_0_delay']} ms); Algo 128 (R5 dropped): {m['val_128_path']} ({m['val_128_delay']} ms); Algo 129: {m['val_129_path']} ({m['val_129_delay']} ms)."),
            ("Automated Tests", "14 pytest tests pass with 93% coverage; invariants verified at 0% exclusion & 100% support."),
        ],
        font_size=16,
    )
    _add_notes(
        s6,
        "TALK SCRIPT (~45s): We used 15 independent seeds per setting (exceeding the 5-seed minimum) and plot "
        "95% Student-t confidence intervals. Before running large sweeps, we validated exact paths, SIDs, "
        "LFIB counts, and SPF runs on a hand-checkable 6-node network.",
    )

    # Slide 7: Delay Results
    s7 = prs.slides.add_slide(blank)
    _add_header(s7, "6. Delay Reduction Results", "Delay-Metric Flex-Algo Gains vs. Exclusion Detour Penalties")
    _add_picture_fit(s7, fig_dir / "fig2_delay_reduction.png", 0.4, 1.2, 6.4, 3.8)
    _add_picture_fit(s7, fig_dir / "fig7_delay_distribution.png", 6.85, 1.2, 6.1, 3.8)
    _add_bullets(
        s7,
        0.55,
        5.1,
        12.2,
        2.1,
        [
            ("Algo 128 (Delay)", f"Cuts delay by {m['a128_0pct_red_pct']}% at 0% excl. and {m['a128_15pct_red_pct']}% ({m['a128_15pct_red_ms']} ms) at 15% excl. (+{m['a128_0pct_cost_pen']}% IGP cost penalty at 0%)."),
            ("Algo 129 (IGP) & 30% Tail", f"Algo 129 degrades delay ({m['a129_15pct_red_pct']}% at 15%); at 30%, short-hop detours pull Algo 128 mean % to {m['a128_30pct_red_pct']}% despite {m['a128_30pct_red_ms']} ms absolute gain."),
        ],
        font_size=14,
    )
    _add_notes(
        s7,
        "TALK SCRIPT (~50s): Delay-optimizing Algo 128 achieves 21.14% delay reduction with zero exclusion "
        "and 11.16% at 15% exclusion. Note an interesting honest finding at 30%: mean relative % turns -7.44% "
        "even though absolute delay is still 2.46 ms lower, because short 1-hop red links force +200% relative "
        "detours. Meanwhile, IGP-metric Algo 129 only inflates delay.",
    )

    # Slide 8: Reachability Results
    s8 = prs.slides.add_slide(blank)
    _add_header(s8, "7. Reachability & Partition Effects", "Partial Deployment Fractures Flex-Algo Far Faster Than Link Exclusion")
    _add_picture_fit(s8, fig_dir / "fig3_reachability_vs_support.png", 0.4, 1.2, 6.2, 3.8)
    _add_picture_fit(s8, fig_dir / "fig8_reachability_heatmap.png", 6.75, 1.2, 6.2, 3.8)
    _add_bullets(
        s8,
        0.55,
        5.1,
        12.2,
        2.1,
        [
            ("Exclusion Effect (100% support)", f"100% reachable at 5% excl., dropping to {m['a128_15pct_reach_part']}% ({m['a128_15pct_comp']} comps) at 15% and {m['a128_30pct_reach_part']}% at 30%."),
            ("Partial Deployment Collapse", f"At 50% support (15% excl.), participant reachability drops to {m['a128_sup50_part']}% and network-wide reachability plunges to {m['a128_sup50_net']}%."),
        ],
        font_size=14,
    )
    _add_notes(
        s8,
        "TALK SCRIPT (~50s): Here we show both reachability denominators. Even among participating routers, "
        "50% support drops reachability to 54.22% because removing non-participating transit routers breaks "
        "backbone bridges. Network-wide reachability drops to 12.84%. The heatmap on the right shows the safe "
        "region of higher measured reachability in the upper-left (>=85% support, <=15% exclusion).",
    )

    # Slide 9: State-Cost Results
    s9 = prs.slides.add_slide(blank)
    _add_header(s9, "8. Control-Plane & LFIB State Cost", "Linear Growth in LFIB Entries and SPF Computations")
    _add_picture_fit(s9, fig_dir / "fig5_lfib_vs_algos.png", 0.45, 1.25, 6.1, 3.85)
    _add_picture_fit(s9, fig_dir / "fig6_spf_vs_algos.png", 6.8, 1.25, 6.1, 3.85)
    _add_bullets(
        s9,
        0.55,
        5.2,
        12.2,
        2.0,
        [
            ("LFIB Scaling", f"Prefix-SID LFIB grows linearly: {m['lfib_pref_0']} (0 Flex) -> {m['lfib_pref_1']} (1) -> {m['lfib_pref_2']} (2) -> {m['lfib_pref_4']} (4); ~+{m['lfib_marginal_2']} entries/algo (+{m['adj_lfib_mean']} constant Adj-SIDs)."),
            ("SPF Scaling", f"Measured SPF executions per router equal 1 + #supported Flex-Algos ({m['spf_0']} -> {m['spf_1']} -> {m['spf_2']} -> {m['spf_4']})."),
        ],
        font_size=14,
    )
    _add_notes(
        s9,
        "TALK SCRIPT (~40s): Router state scales predictably and linearly. Adding each Flex-Algo adds roughly "
        "17.5 to 18 prefix LFIB entries (slightly less than N-1=19 due to unreachable partitions) and exactly "
        "one additional full Dijkstra SPF run per participating router.",
    )

    # Slide 10: Bonus Results
    s10 = prs.slides.add_slide(blank)
    _add_header(s10, "9. Bonus Extensions (B1, B2, B3)", "Label-Stack Compression, Single-Link Resiliency, and GML Loader")
    _add_picture_fit(s10, fig_dir / "fig9_bonus_analysis.png", 0.5, 1.2, 8.1, 4.3)
    _add_bullets(
        s10,
        8.75,
        1.35,
        4.15,
        5.5,
        [
            ("B1 (SID Savings)", f"Algo 128 saves {m['seg_15_saved']} SIDs/path at 15% excl. ({m['seg_15_multi_pct']}% need >=2 Algo-0 SIDs, max {m['seg_15_max']})."),
            ("B2 (Link Failures)", f"At 100% support, 1-link loss is {m['fail_100_128_loss']} pp (vs {m['fail_100_0_loss']} pp in Algo 0); at 50% support, worst-case jumps to {m['fail_50_128_worst']} pp."),
            ("B3 (GML Loader)", "Pure-Python GML+Haversine parser tested on 11-node sample (topology-zoo.org timed out offline)."),
        ],
        font_size=14,
    )
    _add_notes(
        s10,
        "TALK SCRIPT (~45s): Our three bonus modules show: (B1) Flex-Algo replaces multi-SID Algo-0 stacks "
        "of up to 6 labels with a single SID, saving ~0.91-1.12 SIDs per path; (B2) partial deployment reduces "
        "path diversity, increasing single-link failure impact to 23.41 pp worst-case; (B3) our pure-Python "
        "GML loader works on an offline 11-node fixture, while live topology-zoo.org timed out.",
    )

    # Slide 11: Recommendation
    s11 = prs.slides.add_slide(blank)
    _add_header(s11, "10. Engineering Recommendations", "When Is Flex-Algo Worth Its Cost?")
    _add_bullets(
        s11,
        0.7,
        1.4,
        11.9,
        5.5,
        [
            ("Check endpoint coverage", f"At 50% support and 15% exclusion on our 20-router networks, Algo 128 reached {m['a128_sup50_part']}% of participating pairs and {m['a128_sup50_net']}% of all pairs."),
            ("Evaluate link exclusions", "Check which endpoints remain connected after pruning and compare delays on the reachable pairs."),
            ("Budget for router state", "Each added algorithm requires one SPF run at each supporting router and LFIB entries for reachable remote prefixes."),
            ("Choose the number of planes", "We tested 1, 2 and 4 additional algorithms. Starting with one to three useful planes is engineering judgment."),
        ],
        font_size=17,
    )
    _add_notes(
        s11,
        "Use the two reachability denominators to explain partial deployment. The model counts SPF runs. Choose the number of planes based on the paths that need steering and the forwarding state available.",
    )

    # Slide 12: Limitations & Live Demo Cue Sheet
    s12 = prs.slides.add_slide(blank)
    _add_header(s12, "11. Limitations & Live Demo Cue Sheet", "Honest Scope Boundaries and Exact Viva Demo Commands")
    _add_bullets(
        s12,
        0.7,
        1.35,
        11.9,
        5.7,
        [
            ("Limitations", "Synthetic 20-node Waxman graphs; uniform random partial deployment (not clustered); static SPF without TI-LFA or traffic matrices."),
            ("Topology Zoo Honesty", "Upstream topology-zoo.org timed out during fetch; verified GML parser on offline 11-node fixture only."),
            ("Live Demo Command", "python demo.py --seed 42 --algos 2 --excluded 0.15 --support 0.75  (runs in < 2s)"),
            ("What to Show in Demo", "1) Link table & FADs -> 2) Pruned active nodes/links -> 3) Algo 0 vs 128 path delay & Algo-0 SID stack -> 4) LFIB & SPF counters."),
            ("Full Reproduction", "python run_all.py  (runs pytest, 15-seed sweeps, figures, IEEE PDF report, and slides)"),
        ],
        font_size=16,
    )
    _add_notes(
        s12,
        "DEMO SCRIPT & VIVA CUE SHEET (~45s):\n"
        "1. Run: python demo.py\n"
        "2. Point to [3] Pruned Topology: show dropped routers/links.\n"
        "3. Point to [4] Path Comparison: Algo 0 vs Algo 128 delay savings + Algo-0 segment stack.\n"
        "4. Point to [7] Counters: SPF_runs = 1 + supported Flex-Algos; unsupported routers have 0 Flex entries.\n"
        "LIKELY VIVA QUESTIONS:\n"
        "Q1: Why is NetworkX only in spf.py? A: Per project rule, we wrote BFS, pruning, tie-breaking, SID, and state logic ourselves.\n"
        "Q2: Why can relative delay reduction turn negative at 30% exclusion? A: Short 1-hop red links force large relative detours.\n"
        "Q3: Why do participant and network-wide reachability differ? A: Participant divides by P(P-1) (pure partition); network-wide divides by N(N-1).",
    )

    # Slide 13: Conclusion
    s13 = prs.slides.add_slide(blank)
    _add_header(s13, "12. Conclusion", "Summary of Key Findings")
    _add_bullets(
        s13,
        0.7,
        1.5,
        11.9,
        5.2,
        [
            ("Latency & Stack Compression", f"Delay-metric Flex-Algo cuts delay by {m['a128_0pct_red_pct']}% (0% excl.) and {m['a128_15pct_red_pct']}% (15% excl.), saving ~{m['seg_15_saved']} SIDs/path."),
            ("Predictable Router Overhead", f"Linear cost of ~{m['lfib_marginal_2']} Prefix-SID LFIB entries and 1 SPF run per added algorithm."),
            ("Partitioning on the simulated meshes", "Partial deployment (<75%) and heavy link exclusions (>15%) rapidly partition sub-topologies and worsen link-failure loss."),
            ("Reproducible Package", "Complete Python codebase, 14 automated tests (93% coverage), CSV data, 6-page IEEE PDF, and live demo."),
        ],
        font_size=18,
    )
    _add_notes(
        s13,
        "TALK SCRIPT (~30s): In conclusion, SR-MPLS Flex-Algo provides strong latency gains and single-label "
        "simplicity with linear state scaling, provided deployment is widespread and exclusions stay moderate. "
        "Thank you—we are ready for questions and the live demo.",
    )

    out_path = sl_dir / "presentation.pptx"
    prs.save(str(out_path))
    return out_path


if __name__ == "__main__":
    p = build_slides()
    print(f"Built {p}")
