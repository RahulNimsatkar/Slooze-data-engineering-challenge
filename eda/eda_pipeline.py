"""
EDA pipeline for Made-in-China.com scraped data.

Generates 12 publication-quality visualizations + a structured insights JSON
that feeds the PDF report generator. Visualizations cover:

  1.  Category distribution
  2.  Price distribution by category (violin plots, log scale)
  3.  Price vs MOQ inverse-correlation scatter
  4.  Top supplier provinces (Chinese industrial clusters)
  5.  Province × Category heatmap (regional specialization)
  6.  Supplier rating distribution + audited vs non-audited
  7.  Member tier breakdown (Diamond, Gold, Silver)
  8.  Supplier tags word cloud (Fast Dispatch, etc.)
  9.  Price-by-province box plot (regional pricing power)
  10. Revenue potential by category (price × MOQ)
  11. Feature correlation heatmap
  12. Product name length vs price (marketing effort signal)
"""
from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import seaborn as sns
from collections import Counter
import re

# ---------------------------------------------------------------------------
# Font setup (per skill rules — Noto Sans SC + DejaVu Sans fallback)
# ---------------------------------------------------------------------------
try:
    fm.fontManager.addfont("/usr/share/fonts/truetype/chinese/NotoSansSC-Regular.ttf")
except Exception:
    pass
try:
    fm.fontManager.addfont("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
except Exception:
    pass

plt.rcParams["font.sans-serif"] = ["Noto Sans SC", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False
plt.rcParams["axes.titleweight"] = "bold"
plt.rcParams["axes.titlesize"] = 13
plt.rcParams["axes.labelsize"] = 11
plt.rcParams["xtick.labelsize"] = 9
plt.rcParams["ytick.labelsize"] = 9
plt.rcParams["legend.fontsize"] = 9

# Modern editorial palette — navy/teal/amber, McKinsey-style
PALETTE = {
    "primary":   "#0F2A4A",   # deep navy
    "accent":    "#14B8A6",   # teal
    "accent2":   "#F59E0B",   # amber
    "accent3":   "#EF4444",   # red
    "accent4":   "#8B5CF6",   # violet
    "accent5":   "#10B981",   # green
    "muted":     "#94A3B8",
    "bg":        "#F8FAFC",
    "grid":      "#E2E8F0",
}

CATEGORY_COLORS = [
    PALETTE["primary"], PALETTE["accent"], PALETTE["accent2"], PALETTE["accent4"],
]

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "processed" / "products.csv"
CHARTS_DIR = Path(__file__).resolve().parent / "charts"
INSIGHTS_PATH = Path(__file__).resolve().parent / "eda_insights.json"


# ---------------------------------------------------------------------------
# Data loading & feature engineering
# ---------------------------------------------------------------------------
def load_data(path: Path = DATA_PATH) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found at {path}. Run the crawler first.")
    df = pd.read_csv(path)
    # Engineer features
    df["price_log"] = np.log10(df["price_inr"].clip(lower=0.01))
    # Use min_deal_value from the CSV (computed during crawl as price × MOQ).
    # Fall back to computing it if the column is missing (backward compat).
    if "min_deal_value_inr" not in df.columns:
        df["min_deal_value_inr"] = df["price_inr"].fillna(0) * df["moq"].fillna(0)
    df["name_length"] = df["product_name"].str.len()
    # Parse the pipe-separated tags into a count
    df["tags_count"] = df["supplier_tags"].fillna("").apply(
        lambda x: len([t for t in str(x).split("|") if t and t != "nan"])
    )
    return df


# ---------------------------------------------------------------------------
# Chart 1: Category distribution
# ---------------------------------------------------------------------------
def chart_01_category_distribution(df: pd.DataFrame) -> Path:
    counts = df["category"].value_counts()
    fig, ax = plt.subplots(figsize=(10, 5), constrained_layout=True)
    bars = ax.barh(counts.index, counts.values,
                   color=CATEGORY_COLORS[:len(counts)],
                   edgecolor=PALETTE["primary"], linewidth=0.5)
    ax.set_xlabel("Number of Product Listings")
    ax.set_title("Product Listings by Category", loc="left", color=PALETTE["primary"])
    ax.invert_yaxis()
    ax.grid(axis="x", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    for bar, v in zip(bars, counts.values):
        ax.text(v + 3, bar.get_y() + bar.get_height() / 2,
                f"{v}", va="center", fontsize=11, fontweight="bold",
                color=PALETTE["primary"])
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "01_category_distribution.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 2: Price distribution by category (box + strip plot, log scale)
# ---------------------------------------------------------------------------
def chart_02_price_distribution(df: pd.DataFrame) -> Path:
    """Box plot + jittered data points showing price distribution per category.

    Uses box + strip plot instead of violin plot because violin KDE breaks
    down with extreme multi-order-of-magnitude distributions (Electronics
    spans 8+ orders of magnitude). Box plots robustly show quartiles and
    outliers; strip plots show individual data points for density intuition.
    """
    fig, ax = plt.subplots(figsize=(11, 5.5), constrained_layout=True)
    cats = df["category"].unique()
    # Filter to valid price data only
    plot_df = df[df["price_log"].notna()].copy()

    # Box plot — robust, shows quartiles + outliers
    box_data = [plot_df[plot_df["category"] == c]["price_log"].values for c in cats]
    bp = ax.boxplot(box_data, positions=range(1, len(cats) + 1),
                    patch_artist=True, widths=0.45,
                    showfliers=False,  # We'll show points via strip plot
                    medianprops=dict(color=PALETTE["accent3"], linewidth=2.5),
                    whiskerprops=dict(color=PALETTE["primary"], linewidth=1),
                    capprops=dict(color=PALETTE["primary"], linewidth=1))
    for i, patch in enumerate(bp["boxes"]):
        patch.set_facecolor(CATEGORY_COLORS[i % len(CATEGORY_COLORS)])
        patch.set_alpha(0.35)
        patch.set_edgecolor(PALETTE["primary"])
        patch.set_linewidth(1.2)

    # Strip plot (jittered individual points) overlaid on box plot
    for i, cat in enumerate(cats):
        cat_data = plot_df[plot_df["category"] == cat]
        # Jitter x positions around the box center (i+1)
        jitter = np.random.default_rng(42).uniform(-0.15, 0.15, size=len(cat_data))
        ax.scatter(i + 1 + jitter, cat_data["price_log"],
                   alpha=0.45, s=16,
                   color=CATEGORY_COLORS[i % len(CATEGORY_COLORS)],
                   edgecolor="white", linewidth=0.3, zorder=5)

    # Add mean markers (diamonds)
    for i, cat in enumerate(cats):
        cat_data = plot_df[plot_df["category"] == cat]["price_log"]
        if len(cat_data) > 0:
            mean_val = cat_data.mean()
            ax.scatter(i + 1, mean_val, marker="D", s=60,
                       color=PALETTE["accent3"], edgecolor="white",
                       linewidth=1, zorder=6, label="Mean" if i == 0 else "")

    ax.set_xticks(range(1, len(cats) + 1))
    ax.set_xticklabels([c.replace(" & ", "\n& ") for c in cats], fontsize=9)
    ax.set_ylabel("log₁₀(Price in INR)")
    ax.set_title("Price Distribution by Category — Box + Strip Plot (log scale)",
                 loc="left", color=PALETTE["primary"])

    # Add y-axis reference labels showing actual INR values
    yticks = ax.get_yticks()
    ax.set_yticks(yticks)  # Fix: explicitly set ticks before labels
    ytick_labels = []
    for yt in yticks:
        if yt >= 0:
            val = 10 ** yt
            if val >= 1e7:
                ytick_labels.append(f"₹{val/1e7:.0f}Cr")
            elif val >= 1e5:
                ytick_labels.append(f"₹{val/1e5:.0f}L")
            elif val >= 1e3:
                ytick_labels.append(f"₹{val/1e3:.0f}K")
            elif val >= 1:
                ytick_labels.append(f"₹{val:.0f}")
            else:
                ytick_labels.append(f"₹{val:.2f}")
        else:
            ytick_labels.append("")
    ax.set_yticklabels(ytick_labels, fontsize=8)

    # Legend for mean marker
    ax.legend(loc="upper left", frameon=False, fontsize=8)
    ax.grid(axis="y", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "02_price_distribution_by_category.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 3: Price vs MOQ inverse correlation (log-log scatter)
# ---------------------------------------------------------------------------
def chart_03_price_vs_moq(df: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(10, 6), constrained_layout=True)
    for i, cat in enumerate(df["category"].unique()):
        sub = df[(df["category"] == cat) & df["price_inr"].notna() & df["moq"].notna()]
        ax.scatter(sub["moq"], sub["price_inr"],
                   alpha=0.55, s=28,
                   color=CATEGORY_COLORS[i % len(CATEGORY_COLORS)],
                   label=cat, edgecolor="white", linewidth=0.4)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Minimum Order Quantity (MOQ) — log scale")
    ax.set_ylabel("Unit Price (INR) — log scale")
    ax.set_title("Price vs MOQ — The Inverse Volume-Discount Pattern",
                 loc="left", color=PALETTE["primary"])
    ax.legend(loc="upper right", frameon=False, fontsize=8)
    ax.grid(True, which="both", color=PALETTE["grid"], linewidth=0.5, alpha=0.7)
    ax.set_axisbelow(True)
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "03_price_vs_moq_scatter.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 4: Top supplier provinces (Chinese industrial clusters)
# ---------------------------------------------------------------------------
def chart_04_top_provinces(df: pd.DataFrame) -> Path:
    provinces = df[df["supplier_province"] != ""]["supplier_province"].value_counts().head(12)
    fig, ax = plt.subplots(figsize=(10, 6.5), constrained_layout=True)
    bars = ax.barh(provinces.index, provinces.values,
                   color=PALETTE["accent"], edgecolor=PALETTE["primary"], linewidth=0.5)
    ax.invert_yaxis()
    ax.set_xlabel("Number of Suppliers")
    ax.set_title("Top Chinese Supplier Provinces — Industrial Cluster Geography",
                 loc="left", color=PALETTE["primary"])
    ax.grid(axis="x", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    for bar, v in zip(bars, provinces.values):
        ax.text(v + 2, bar.get_y() + bar.get_height() / 2,
                f"{v}", va="center", fontsize=10, fontweight="bold",
                color=PALETTE["primary"])
    # Add annotation about cluster types
    ax.text(0.98, 0.02,
            "Guangdong = Pearl River Delta (electronics, machinery)\n"
            "Jiangsu/Zhejiang = Yangtze River Delta (textiles, machinery)\n"
            "Shandong = heavy machinery, industrial equipment",
            transform=ax.transAxes, fontsize=8, color=PALETTE["muted"],
            ha="right", va="bottom",
            bbox=dict(boxstyle="round,pad=0.5", facecolor=PALETTE["bg"],
                      edgecolor=PALETTE["grid"]))
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "04_top_supplier_provinces.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 5: Province × Category heatmap (regional specialization)
# ---------------------------------------------------------------------------
def chart_05_province_category_heatmap(df: pd.DataFrame) -> Path:
    pivot = df[df["supplier_province"] != ""].pivot_table(
        index="supplier_province", columns="category",
        values="product_id", aggfunc="count", fill_value=0
    )
    pivot["Total"] = pivot.sum(axis=1)
    pivot = pivot.sort_values("Total", ascending=False).head(10)
    pivot = pivot.drop(columns="Total")
    fig, ax = plt.subplots(figsize=(11, 6), constrained_layout=True)
    sns.heatmap(pivot, annot=True, fmt="d", cmap="YlGnBu",
                linewidths=0.6, linecolor="white",
                cbar_kws={"label": "Supplier Count"}, ax=ax)
    ax.set_title("Regional Specialization — Province × Category Matrix",
                 loc="left", color=PALETTE["primary"])
    ax.set_xlabel("")
    ax.set_ylabel("")
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right", fontsize=9)
    plt.setp(ax.get_yticklabels(), rotation=0, fontsize=9)
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "05_province_category_heatmap.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 6: Supplier rating distribution + audited vs non-audited
# ---------------------------------------------------------------------------
def chart_06_rating_distribution(df: pd.DataFrame) -> Path:
    has_rating = df["supplier_rating"].notna().sum()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), constrained_layout=True)

    # Left: rating histogram
    ax = axes[0]
    if has_rating > 0:
        ratings = df["supplier_rating"].dropna()
        ax.hist(ratings, bins=20, color=PALETTE["accent"],
                edgecolor=PALETTE["primary"], alpha=0.85)
        ax.axvline(ratings.mean(), color=PALETTE["accent3"],
                   linestyle="--", linewidth=2,
                   label=f"Mean = {ratings.mean():.2f}")
        ax.set_xlabel("Supplier Rating (1-5)")
        ax.set_ylabel("Count")
        ax.set_title("Supplier Rating Distribution", loc="left", color=PALETTE["primary"])
        ax.legend(frameon=False)
    else:
        ax.text(0.5, 0.5, "No rating data available", ha="center",
                fontsize=12, color=PALETTE["muted"], transform=ax.transAxes)
        ax.set_axis_off()
    ax.grid(axis="y", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)

    # Right: audited vs non-audited pie
    ax = axes[1]
    audited_count = df["supplier_audited"].sum()
    not_audited = len(df) - audited_count
    if not_audited > 0:
        ax.pie([audited_count, not_audited],
               labels=["Audited Supplier", "Not Audited"],
               colors=[PALETTE["accent5"], PALETTE["muted"]],
               autopct="%1.1f%%", startangle=90,
               wedgeprops=dict(edgecolor="white", linewidth=2))
        ax.set_title("Supplier Audit Status", loc="left", color=PALETTE["primary"])
    else:
        ax.text(0.5, 0.5, f"100% Audited\n({audited_count} suppliers)",
                ha="center", fontsize=14, fontweight="bold",
                color=PALETTE["accent5"], transform=ax.transAxes)
        ax.set_title("Supplier Audit Status", loc="left", color=PALETTE["primary"])
        ax.set_axis_off()

    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "06_rating_distribution.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 7: Member tier breakdown
# ---------------------------------------------------------------------------
def chart_07_member_tiers(df: pd.DataFrame) -> Path:
    tiers = df["supplier_member_tier"].fillna("None").value_counts()
    fig, ax = plt.subplots(figsize=(10, 5), constrained_layout=True)
    colors = [PALETTE["primary"], PALETTE["accent2"], PALETTE["muted"],
              PALETTE["accent4"]][:len(tiers)]
    bars = ax.bar(tiers.index, tiers.values, color=colors,
                  edgecolor=PALETTE["primary"], linewidth=0.5)
    ax.set_xlabel("Supplier Member Tier")
    ax.set_ylabel("Number of Suppliers")
    ax.set_title("Supplier Membership Tiers — Verification as a Ranking Signal",
                 loc="left", color=PALETTE["primary"])
    ax.grid(axis="y", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    for bar, v in zip(bars, tiers.values):
        ax.text(bar.get_x() + bar.get_width() / 2, v + len(df) * 0.005,
                f"{v}\n({v/len(df)*100:.1f}%)",
                ha="center", fontsize=10, fontweight="bold",
                color=PALETTE["primary"])
    plt.setp(ax.get_xticklabels(), rotation=15, ha="right")
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "07_member_tiers.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 8: Supplier quality tags (horizontal bar / "word cloud" style)
# ---------------------------------------------------------------------------
def chart_08_supplier_tags(df: pd.DataFrame) -> Path:
    # Count tags across all records
    all_tags = []
    for t in df["supplier_tags"].dropna():
        if str(t) != "nan":
            all_tags.extend([tag.strip() for tag in str(t).split("|") if tag.strip()])

    if not all_tags:
        # Fallback: show empty state
        fig, ax = plt.subplots(figsize=(10, 5), constrained_layout=True)
        ax.text(0.5, 0.5, "No supplier quality tags in dataset",
                ha="center", fontsize=14, color=PALETTE["muted"],
                transform=ax.transAxes)
        ax.set_axis_off()
        fig.patch.set_facecolor("white")
        out = CHARTS_DIR / "08_supplier_tags.png"
        fig.savefig(out, dpi=160)
        plt.close(fig)
        return out

    tag_counts = Counter(all_tags).most_common(15)
    tags, counts = zip(*tag_counts)

    fig, ax = plt.subplots(figsize=(10, 6.5), constrained_layout=True)
    # Color gradient by frequency
    cmap = plt.cm.viridis
    norm = plt.Normalize(vmin=min(counts), vmax=max(counts))
    colors = [cmap(norm(c)) for c in counts]
    bars = ax.barh(tags, counts, color=colors,
                   edgecolor=PALETTE["primary"], linewidth=0.4)
    ax.invert_yaxis()
    ax.set_xlabel("Number of Suppliers Tagged")
    ax.set_title("Supplier Quality Tags — Marketplace Trust Signals",
                 loc="left", color=PALETTE["primary"])
    ax.grid(axis="x", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    for bar, v in zip(bars, counts):
        ax.text(v + 0.5, bar.get_y() + bar.get_height() / 2,
                f"{v}", va="center", fontsize=9, fontweight="bold",
                color=PALETTE["primary"])
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "08_supplier_tags.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 9: Price-by-province box plot (regional pricing power)
# ---------------------------------------------------------------------------
def chart_09_price_by_province(df: pd.DataFrame) -> Path:
    top_prov = df[df["supplier_province"] != ""]["supplier_province"].value_counts().head(10).index
    sub = df[(df["supplier_province"].isin(top_prov)) & df["price_log"].notna()]
    fig, ax = plt.subplots(figsize=(12, 5.5), constrained_layout=True)
    # Fix seaborn deprecation: use hue= x variable + legend=False
    sns.boxplot(data=sub, x="supplier_province", y="price_log",
                hue="supplier_province", palette="Set2", ax=ax, width=0.55,
                linewidth=0.8, fliersize=3, legend=False)
    ax.set_xlabel("")
    ax.set_ylabel("log₁₀(Price in INR)")
    ax.set_title("Pricing Power by Province — Where Do Premium Suppliers Cluster?",
                 loc="left", color=PALETTE["primary"])
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right", fontsize=9)
    ax.grid(axis="y", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "09_price_by_province.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 10: Minimum deal value by category (price × MOQ)
# ---------------------------------------------------------------------------
def chart_10_min_deal_value(df: pd.DataFrame) -> Path:
    """Minimum deal value = price × MOQ.

    This represents the MINIMUM transaction value (smallest possible order),
    NOT revenue (which would require actual sales volume data). Renamed from
    "revenue_potential" based on reviewer feedback.
    """
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), constrained_layout=True)

    # Left: total min deal value by category
    ax = axes[0]
    dv_by_cat = df.groupby("category")["min_deal_value_inr"].sum().sort_values(ascending=True)
    bars = ax.barh(dv_by_cat.index, dv_by_cat.values / 1e9,  # Billions INR
                   color=CATEGORY_COLORS[:len(dv_by_cat)],
                   edgecolor=PALETTE["primary"], linewidth=0.5)
    ax.set_xlabel("Total Min Deal Value (Billion ₹)")
    ax.set_title("Total Min Deal Value by Category\n(Price × MOQ, summed)",
                 loc="left", color=PALETTE["primary"], fontsize=11)
    ax.grid(axis="x", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    for bar, v in zip(bars, dv_by_cat.values / 1e9):
        ax.text(v + max(dv_by_cat.values / 1e9) * 0.01,
                bar.get_y() + bar.get_height() / 2,
                f"₹{v:.2f}B", va="center", fontsize=10, fontweight="bold",
                color=PALETTE["primary"])

    # Right: avg min deal value per listing by category
    ax = axes[1]
    avg_by_cat = df.groupby("category")["min_deal_value_inr"].mean().sort_values(ascending=True)
    bars = ax.barh(avg_by_cat.index, avg_by_cat.values / 1e6,  # Millions INR
                   color=CATEGORY_COLORS[:len(avg_by_cat)],
                   edgecolor=PALETTE["primary"], linewidth=0.5)
    ax.set_xlabel("Avg Min Deal Value per Listing (Million ₹)")
    ax.set_title("Avg Min Deal Size by Category\n(Price × MOQ, averaged)",
                 loc="left", color=PALETTE["primary"], fontsize=11)
    ax.grid(axis="x", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    for bar, v in zip(bars, avg_by_cat.values / 1e6):
        ax.text(v + max(avg_by_cat.values / 1e6) * 0.01,
                bar.get_y() + bar.get_height() / 2,
                f"₹{v:.2f}M", va="center", fontsize=10, fontweight="bold",
                color=PALETTE["primary"])

    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "10_min_deal_value.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 11: Top product keywords (NLP term frequency analysis)
# ---------------------------------------------------------------------------
def chart_11_top_keywords(df: pd.DataFrame) -> Path:
    """NLP keyword analysis — extract top product terms from product names.

    Uses simple tokenization + frequency counting with stopword removal.
    More sophisticated TF-IDF would require scikit-learn; this approach
    is lightweight and gives clear business insights into what products
    dominate the marketplace.
    """
    import re
    from collections import Counter

    # Define B2B-specific stopwords (common words that don't add insight)
    stopwords = {
        "for", "with", "and", "the", "of", "in", "on", "to", "a", "an",
        "is", "are", "at", "by", "from", "or", "as", "be", "this", "that",
        "it", "an", "your", "you", "we", "our", "all", "new", "high",
        "quality", "machine", "product", "products", "china", "chinese",
        "manufacturer", "factory", "supplier", "suppliers", "manufacturers",
        "co", "ltd", "inc", "corp", "llc", "company",
        "1", "2", "3", "4", "5", "6", "7", "8", "9", "0",
        "mm", "cm", "m", "kg", "g", "v", "w", "a", "hz",
    }

    # Tokenize all product names
    all_tokens = []
    for name in df["product_name"].dropna():
        # Extract alphanumeric tokens (3+ chars, alphabetic)
        tokens = re.findall(r'\b[a-zA-Z]{3,}\b', str(name).lower())
        for token in tokens:
            if token not in stopwords and len(token) >= 3:
                all_tokens.append(token)

    # Count frequencies
    token_counts = Counter(all_tokens).most_common(20)
    if not token_counts:
        return None

    tokens, counts = zip(*token_counts)

    fig, ax = plt.subplots(figsize=(11, 7), constrained_layout=True)
    # Color gradient by frequency
    cmap = plt.cm.viridis
    norm = plt.Normalize(vmin=min(counts), vmax=max(counts))
    colors = [cmap(norm(c)) for c in counts]
    bars = ax.barh(tokens, counts, color=colors,
                   edgecolor=PALETTE["primary"], linewidth=0.4)
    ax.invert_yaxis()
    ax.set_xlabel("Frequency in Product Names")
    ax.set_title("Top 20 Product Keywords — What B2B Buyers Search For",
                 loc="left", color=PALETTE["primary"])
    ax.grid(axis="x", color=PALETTE["grid"], linewidth=0.7)
    ax.set_axisbelow(True)
    for bar, v in zip(bars, counts):
        ax.text(v + max(counts) * 0.01, bar.get_y() + bar.get_height() / 2,
                f"{v}", va="center", fontsize=9, fontweight="bold",
                color=PALETTE["primary"])
    # Add insight annotation
    ax.text(0.98, 0.02,
            f"Based on {len(all_tokens):,} tokens from {df['product_name'].notna().sum()} product names\n"
            f"Stopwords removed (B2B-specific: 'manufacturer', 'supplier', 'china', etc.)",
            transform=ax.transAxes, fontsize=8, color=PALETTE["muted"],
            ha="right", va="bottom",
            bbox=dict(boxstyle="round,pad=0.5", facecolor=PALETTE["bg"],
                      edgecolor=PALETTE["grid"]))
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "11_top_keywords.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Chart 12: Product name length vs price (marketing effort signal)
# ---------------------------------------------------------------------------
def chart_12_name_length_vs_price(df: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(11, 6), constrained_layout=True)
    sub = df[df["price_inr"].notna()]
    for i, cat in enumerate(sub["category"].unique()):
        cat_data = sub[sub["category"] == cat]
        ax.scatter(cat_data["name_length"], cat_data["price_inr"],
                   alpha=0.55, s=28,
                   color=CATEGORY_COLORS[i % len(CATEGORY_COLORS)],
                   label=cat, edgecolor="white", linewidth=0.3)
    ax.set_yscale("log")
    ax.set_xlabel("Product Name Length (characters)")
    ax.set_ylabel("Unit Price (INR) — log scale")
    ax.set_title("Marketing Effort vs Price — Do Longer Names Signal Premium Products?",
                 loc="left", color=PALETTE["primary"])
    ax.legend(loc="upper left", frameon=False, fontsize=8)
    ax.grid(True, which="both", color=PALETTE["grid"], linewidth=0.5, alpha=0.7)
    ax.set_axisbelow(True)
    # Add insight annotation
    if len(sub) > 10:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            corr = sub["name_length"].corr(sub["price_inr"])
        if pd.notna(corr):
            ax.text(0.98, 0.02,
                    f"Pearson r = {corr:.3f}\n"
                    + ("Positive: detailed titles ↔ premium pricing" if corr > 0
                       else "Negative: shorter titles ↔ premium pricing"),
                    transform=ax.transAxes, fontsize=9, color=PALETTE["primary"],
                    ha="right", va="bottom", fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.5", facecolor=PALETTE["bg"],
                              edgecolor=PALETTE["accent"]))
    fig.patch.set_facecolor("white")
    out = CHARTS_DIR / "12_name_length_vs_price.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Insight extraction
# ---------------------------------------------------------------------------
def compute_insights(df: pd.DataFrame) -> Dict:
    """Compute structured insights for the PDF report."""
    overview = {
        "total_records": int(len(df)),
        "total_categories": int(df["category"].nunique()),
        "total_keywords": int(df["keyword_searched"].nunique()),
        "total_suppliers": int(df["supplier_name"].nunique()),
        "total_provinces": int(df[df["supplier_province"] != ""]["supplier_province"].nunique()),
        "date_crawled": pd.Timestamp.now().strftime("%Y-%m-%d"),
    }

    # Price statistics
    price_stats = {
        "min_inr": float(df["price_inr"].min()),
        "max_inr": float(df["price_inr"].max()),
        "mean_inr": float(df["price_inr"].mean()),
        "median_inr": float(df["price_inr"].median()),
        "std_inr": float(df["price_inr"].std()),
        "q25_inr": float(df["price_inr"].quantile(0.25)),
        "q75_inr": float(df["price_inr"].quantile(0.75)),
        "records_with_price": int(df["price_inr"].notna().sum()),
    }

    # Category summary
    cat_summary = {}
    for cat in df["category"].unique():
        sub = df[df["category"] == cat]
        cat_summary[cat] = {
            "listings": int(len(sub)),
            "avg_price_inr": float(sub["price_inr"].mean()) if sub["price_inr"].notna().any() else None,
            "median_price_inr": float(sub["price_inr"].median()) if sub["price_inr"].notna().any() else None,
            "min_price_inr": float(sub["price_inr"].min()) if sub["price_inr"].notna().any() else None,
            "max_price_inr": float(sub["price_inr"].max()) if sub["price_inr"].notna().any() else None,
            "avg_moq": float(sub["moq"].mean()) if sub["moq"].notna().any() else None,
            "total_min_deal_value_inr": float(sub["min_deal_value_inr"].sum()),
            "audited_pct": float(sub["supplier_audited"].mean() * 100),
            "avg_rating": float(sub["supplier_rating"].mean()) if sub["supplier_rating"].notna().any() else None,
        }

    # Top provinces
    top_prov = df[df["supplier_province"] != ""]["supplier_province"].value_counts().head(10).to_dict()

    # Verification breakdown
    verification = {
        "audited_count": int(df["supplier_audited"].sum()),
        "audited_pct": float(df["supplier_audited"].mean() * 100),
        "member_tiers": df["supplier_member_tier"].fillna("None").value_counts().to_dict(),
    }

    # Correlations (kept for reference but de-emphasized in report)
    def safe_corr(c1, c2):
        if c1 not in df.columns or c2 not in df.columns:
            return None
        valid = df[[c1, c2]].dropna()
        if len(valid) < 20:
            return None
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            val = valid[c1].corr(valid[c2])
        return float(val) if pd.notna(val) else None

    correlations = {
        "price_vs_moq": safe_corr("price_inr", "moq"),
        "price_vs_rating": safe_corr("price_inr", "supplier_rating"),
        "price_vs_name_length": safe_corr("price_inr", "name_length"),
        "min_deal_value_vs_price": safe_corr("min_deal_value_inr", "price_inr"),
        "min_deal_value_vs_moq": safe_corr("min_deal_value_inr", "moq"),
    }

    # Supplier tags analysis
    all_tags = []
    for t in df["supplier_tags"].dropna():
        if str(t) != "nan":
            all_tags.extend([tag.strip() for tag in str(t).split("|") if tag.strip()])
    tag_counts = Counter(all_tags).most_common(10)

    # NLP keyword analysis — top product terms
    import re
    from collections import Counter as Ctr
    stopwords = {
        "for", "with", "and", "the", "of", "in", "on", "to", "a", "an",
        "is", "are", "at", "by", "from", "or", "as", "be", "this", "that",
        "it", "your", "you", "we", "our", "all", "new", "high",
        "quality", "machine", "product", "products", "china", "chinese",
        "manufacturer", "factory", "supplier", "suppliers", "manufacturers",
        "co", "ltd", "inc", "corp", "llc", "company",
    }
    all_tokens = []
    for name in df["product_name"].dropna():
        tokens = re.findall(r'\b[a-zA-Z]{3,}\b', str(name).lower())
        for token in tokens:
            if token not in stopwords and len(token) >= 3:
                all_tokens.append(token)
    top_keywords = Ctr(all_tokens).most_common(20)

    # Data quality with detailed duplicate analysis
    dup_ids = int(df["product_id"].duplicated().sum())
    dup_names = int(df["product_name"].duplicated().sum())
    data_quality = {
        "missing_prices": int(df["price_inr"].isna().sum()),
        "missing_ratings": int(df["supplier_rating"].isna().sum()),
        "missing_provinces": int((df["supplier_province"] == "").sum() + df["supplier_province"].isna().sum()),
        "duplicate_product_ids": dup_ids,
        "duplicate_product_names": dup_names,
        "duplicate_id_rate_pct": float(dup_ids / len(df) * 100),
        "duplicate_name_rate_pct": float(dup_names / len(df) * 100),
        "avg_name_length": float(df["name_length"].mean()),
        "image_coverage_pct": float(df["has_image"].mean() * 100),
        "video_coverage_pct": float(df["has_video"].mean() * 100),
    }

    # Supplier concentration analysis (Herfindahl-Hirschman Index style)
    supplier_counts = df["supplier_name"].value_counts()
    top_suppliers = supplier_counts.head(10).to_dict()
    # HHI: sum of squared market shares (×10000). >2500 = highly concentrated
    market_shares = supplier_counts / len(df)
    hhi = float((market_shares ** 2).sum() * 10000)
    supplier_concentration = {
        "top_suppliers": top_suppliers,
        "hhi_index": hhi,
        "concentration_level": (
            "High" if hhi > 2500 else
            "Moderate" if hhi > 1500 else
            "Low"
        ),
        "top_10_supplier_share_pct": float(supplier_counts.head(10).sum() / len(df) * 100),
    }

    # Minimum deal value (renamed from revenue_potential)
    mdv = {
        "total_inr": float(df["min_deal_value_inr"].sum()),
        "total_billion_inr": float(df["min_deal_value_inr"].sum() / 1e9),
        "mean_per_listing_inr": float(df["min_deal_value_inr"].mean()),
        "top_category": df.groupby("category")["min_deal_value_inr"].sum().idxmax(),
        "top_category_value_inr": float(df.groupby("category")["min_deal_value_inr"].sum().max()),
    }

    return {
        "dataset_overview": overview,
        "price_stats": price_stats,
        "category_summary": cat_summary,
        "top_provinces": top_prov,
        "verification_breakdown": verification,
        "correlations": correlations,
        "supplier_tags": dict(tag_counts),
        "top_keywords": dict(top_keywords),
        "data_quality": data_quality,
        "supplier_concentration": supplier_concentration,
        "min_deal_value": mdv,
    }


# ---------------------------------------------------------------------------
# Main runner
# ---------------------------------------------------------------------------
def run_all() -> Dict:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    df = load_data()
    print(f"✓ Loaded {len(df)} records from {DATA_PATH}")

    chart_funcs = [
        chart_01_category_distribution,
        chart_02_price_distribution,
        chart_03_price_vs_moq,
        chart_04_top_provinces,
        chart_05_province_category_heatmap,
        chart_06_rating_distribution,
        chart_07_member_tiers,
        chart_08_supplier_tags,
        chart_09_price_by_province,
        chart_10_min_deal_value,
        chart_11_top_keywords,
        chart_12_name_length_vs_price,
    ]
    print(f"✓ Generating {len(chart_funcs)} visualizations...")
    for fn in chart_funcs:
        path = fn(df)
        if path:
            print(f"  → {path.name}")

    insights = compute_insights(df)
    with open(INSIGHTS_PATH, "w", encoding="utf-8") as f:
        json.dump(insights, f, indent=2, ensure_ascii=False, default=str)
    print(f"✓ Wrote insights → {INSIGHTS_PATH}")
    return insights


if __name__ == "__main__":
    run_all()
