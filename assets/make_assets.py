"""Generate architecture diagram + benchmark chart (muted colours, no overlap)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

NAVY, ORANGE, TEAL, GREY, LIGHT = "#16324f", "#b35c1e", "#2e6f6a", "#5b6b7a", "#eef3f7"

def box(ax, x, y, w, h, title, body, face="white", edge=NAVY):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.03",
                                facecolor=face, edgecolor=edge, lw=1.4))
    ax.text(x + w/2, y + h - 0.09, title, ha="center", va="top", fontsize=11, weight="bold", color=NAVY)
    ax.text(x + w/2, y + h - 0.24, body, ha="center", va="top", fontsize=8.5, color=GREY, linespacing=1.5)

def arrow(ax, a, b, label=""):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=14, color=GREY, lw=1.3,
                                 shrinkA=2, shrinkB=2))
    if label:
        ax.text((a[0]+b[0])/2, (a[1]+b[1])/2 + 0.03, label, ha="center", fontsize=8, color=GREY)

fig, ax = plt.subplots(figsize=(12, 6.2)); ax.set_xlim(0, 12); ax.set_ylim(0, 6.2); ax.axis("off")
ax.text(6, 5.95, "Agent Flight Recorder", ha="center", fontsize=17, weight="bold", color=NAVY)
ax.text(6, 5.58, "Record every dependency answer once. Replay it forever.", ha="center", fontsize=11, color=ORANGE)
box(ax, 0.3, 3.6, 2.5, 1.5, "Your agent", "deterministic core\nmodel only classifies", LIGHT)
box(ax, 3.6, 3.6, 2.6, 1.5, "FlightRecorder", "wraps model · tools\nstate · clock", "white", TEAL)
box(ax, 7.0, 3.6, 2.2, 1.5, "Live world", "Gemini model\norder / carrier / policy APIs", LIGHT)
box(ax, 9.9, 3.6, 1.9, 1.5, "Hash-chained trace", "request + response\nor error, per step", "white", ORANGE)
arrow(ax, (2.8, 4.5), (3.6, 4.5)); arrow(ax, (6.2, 4.5), (7.0, 4.5), "live call")
arrow(ax, (9.2, 4.35), (9.9, 4.35), "record")
box(ax, 0.3, 0.7, 3.4, 1.7, "Deterministic replay", "same agent code, recorded\nanswers only — no network,\nno model, no clock drift", "white", TEAL)
box(ax, 4.3, 0.7, 3.4, 1.7, "Counterfactual replay", "change ONE recorded answer\n(e.g. delay 74h → 6h),\nre-run, see the new outcome", "white", ORANGE)
box(ax, 8.3, 0.7, 3.4, 1.7, "First-divergence diff", "first step where two traces\npart ways, field by field —\ncause, not just effect", "white", NAVY)
arrow(ax, (10.8, 3.6), (10.0, 2.4)); arrow(ax, (10.4, 3.6), (6.0, 2.4)); arrow(ax, (10.0, 3.6), (2.0, 2.4))
plt.tight_layout(); plt.savefig("assets/architecture.png", dpi=200, bbox_inches="tight"); plt.close()

cats = ["API value\nchanged", "Tool\ntimeout", "Event\nreordering", "Overall"]
base = [2, 0, 2, 4]; prop = [10, 10, 10, 30]; totals = [10, 10, 10, 30]
fig, ax = plt.subplots(figsize=(9, 4.6))
x = range(len(cats)); w = 0.38
ax.bar([i - w/2 for i in x], [b/t*100 for b, t in zip(base, totals)], w,
       label="Structured logs + live rerun", color="#c98a5a")
ax.bar([i + w/2 for i in x], [p/t*100 for p, t in zip(prop, totals)], w,
       label="Recorded replay", color=TEAL)
for i, (b, p, t) in enumerate(zip(base, prop, totals)):
    ax.text(i - w/2, b/t*100 + 2, f"{b}/{t}", ha="center", fontsize=10, color=NAVY)
    ax.text(i + w/2, p/t*100 + 2, f"{p}/{t}", ha="center", fontsize=10, color=NAVY)
ax.set_xticks(list(x)); ax.set_xticklabels(cats)
ax.set_ylabel("Yesterday's decision reproduced (%)"); ax.set_ylim(0, 118)
ax.set_title("Can you reproduce yesterday's agent run today? (30 scenarios)", color=NAVY, weight="bold")
ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5,1.14), ncol=2); ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig("assets/benchmark.png", dpi=200, bbox_inches="tight"); plt.close()
print("wrote assets/architecture.png assets/benchmark.png")
