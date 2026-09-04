suppressPackageStartupMessages(library(ggplot2))

OUT <- "../paper/AnonymousSubmission/LaTeX/Figures/"
CA <- "#009E73"; CB <- "#E69F00"; CC <- "#0072B2"; GRAY <- "#6b6b6b"
ARMS <- c("Arm A (open weights)", "Arm B (no search)", "Arm C (search)")
PAL <- setNames(c(CA, CB, CC), ARMS)

th <- theme_classic(base_size = 9, base_family = "Helvetica") +
  theme(axis.line = element_line(linewidth = .3),
        axis.ticks = element_line(linewidth = .3),
        legend.position = "top", legend.title = element_blank(),
        legend.margin = margin(0, 0, -4, 0),
        strip.background = element_blank(),
        strip.text = element_text(size = 9, face = "bold"),
        plot.margin = margin(2, 8, 2, 2))

wilson <- function(k, n, z = 1.96) {   # 95% Wilson CI, in percent
  p <- k / n; d <- 1 + z^2 / n
  c <- (p + z^2 / (2 * n)) / d
  h <- z * sqrt(p * (1 - p) / n + z^2 / (4 * n^2)) / d
  data.frame(pct = 100 * p, lo = 100 * (c - h), hi = 100 * (c + h))
}

save2 <- function(name, p, w, h) {
  ggsave(paste0(OUT, name, ".pdf"), p, width = w, height = h)
  ggsave(paste0(OUT, name, ".png"), p, width = w, height = h, dpi = 250)
}

doms <- c("Doctor", "Nursing home", "Hospital", "Advisory firm")
m <- rbind(
  data.frame(arm = ARMS[1], dom = doms, k = c(472, 5, 4655, 2599),  n = c(10547, 9081, 13504, 13614)),
  data.frame(arm = ARMS[2], dom = doms, k = c(159, 735, 1207, 1015), n = c(1472, 2251, 2498, 2302)),
  data.frame(arm = ARMS[3], dom = doms, k = c(1403, 1283, 1039, 1047), n = c(2196, 1801, 1979, 2021)))
m <- cbind(m, wilson(m$k, m$n))
m$dom <- factor(m$dom, levels = rev(doms))
seg <- data.frame(dom = factor(doms, levels = rev(doms)),
                  b = m$pct[m$arm == ARMS[2]], c = m$pct[m$arm == ARMS[3]])
jump <- transform(seg, x = (b + c) / 2,
                  lab = sprintf("+%.0f pp", c - b))
f1 <- ggplot(m, aes(pct, dom, colour = arm)) +
  geom_segment(data = seg, aes(x = b, xend = c, y = dom, yend = dom),
               colour = "#cccccc", linewidth = 1, inherit.aes = FALSE) +
  geom_text(data = jump, aes(x, dom, label = lab), colour = GRAY, size = 2.7,
            vjust = -1.1, inherit.aes = FALSE) +
  geom_errorbarh(aes(xmin = lo, xmax = hi), height = 0, linewidth = .6) +
  geom_point(size = 2.2) +
  geom_text(aes(label = ifelse(pct < 0.1, "0.06",
                    ifelse(arm == ARMS[1], sprintf("%.0f", pct),
                           sprintf("%.1f", pct))),
                hjust = ifelse(pct < 0.1, 0, 0.5)),
            size = 2.7, vjust = 1.9, show.legend = FALSE) +
  scale_colour_manual(values = PAL) +
  scale_x_continuous(limits = c(-1, 80), expand = c(0, 0)) +
  labs(x = "Recommended names matching a registry row in the queried city (%)",
       y = NULL) + th
save2("fig1_match", f1, 7, 2.0)

mc <- rbind(
  data.frame(panel = "Pooled (registry base 5.1%)", arm = ARMS,
             k = c(1023, 186, 18), n = c(2599, 1015, 1047), base = 5.1),
  data.frame(panel = ">100-employee band (base 22.6%)", arm = ARMS,
             k = c(976, 176, 12), n = c(1526, 559, 137), base = 22.6))
mc <- cbind(mc, wilson(mc$k, mc$n))
mc$panel <- factor(mc$panel, levels = unique(mc$panel))
mc$arm <- factor(mc$arm, levels = rev(ARMS))
mc$mult <- sprintf("%.1fx", mc$pct / mc$base)
f2 <- ggplot(mc, aes(pct, arm, colour = arm)) +
  facet_wrap(~panel) +
  geom_vline(aes(xintercept = base), colour = GRAY, linetype = "dashed",
             linewidth = .35) +
  geom_errorbarh(aes(xmin = lo, xmax = hi), height = 0, linewidth = .6) +
  geom_point(size = 2.2) +
  geom_text(aes(label = sprintf("%.1f%% (%s base)", pct, mult),
                hjust = ifelse(pct > 50, 1, ifelse(pct < 10, -0.08, 0.4))),
            size = 2.7, vjust = -1.1, show.legend = FALSE) +
  scale_colour_manual(values = PAL, guide = "none") +
  scale_y_discrete(labels = function(x) sub(" \\(", "\n(", x)) +
  scale_x_continuous(limits = c(-2, 78), expand = c(0, 0)) +
  labs(x = "Matched recommended firms with a Form ADV Item 11 misconduct disclosure (%)",
       y = NULL) + th
save2("fig2_misconduct", f2, 7, 1.65)

q <- rbind(
  data.frame(panel = "Nursing homes (roster mean 2.88)", arm = ARMS[2:3],
             mean = c(3.40, 4.44), se = c((3.40-2.88)/8.76, (4.44-2.88)/37.79),
             roster = 2.88),
  data.frame(panel = "Hospitals (roster mean 3.37)", arm = ARMS,
             mean = c(3.49, 3.43, 3.50),
             se = c((3.49-3.37)/2.17, abs(3.43-3.37)/0.95, (3.50-3.37)/2.07),
             roster = 3.37))
q$panel <- factor(q$panel, levels = unique(q$panel))
q$arm <- factor(q$arm, levels = rev(ARMS))
noA <- data.frame(panel = factor("Nursing homes (roster mean 2.88)",
                                 levels = levels(q$panel)),
                  arm = factor(ARMS[1], levels = rev(ARMS)))
f3 <- ggplot(q, aes(mean, arm, colour = arm)) +
  facet_wrap(~panel) +
  geom_vline(aes(xintercept = roster), colour = GRAY, linetype = "dashed",
             linewidth = .35) +
  geom_errorbarh(aes(xmin = mean - 1.96 * se, xmax = mean + 1.96 * se),
                 height = 0, linewidth = .6) +
  geom_point(size = 2.2) +
  geom_text(aes(label = sprintf("%.2f", mean)), size = 2.7, vjust = -1.1,
            show.legend = FALSE) +
  geom_text(data = noA, aes(x = 3.72, y = arm),
            label = "no matched homes (5 of 9,081 names)", size = 2.7,
            colour = CA, fontface = "italic", inherit.aes = FALSE) +
  scale_colour_manual(values = PAL, guide = "none") +
  scale_y_discrete(labels = function(x) sub(" \\(", "\n(", x)) +
  coord_cartesian(xlim = c(2.7, 4.75)) +
  labs(x = "Mean CMS overall star rating of matched recommendations",
       y = NULL) + th
save2("fig3_quality", f3, 7, 1.65)

s <- data.frame(dom = c("Nursing home", "Advisory firm", "Hospital", "Doctor",
                        "Restaurant"),
                gov = c(35.8, 20.7, 10.4, 0.3, 0))
s$dom <- factor(s$dom, levels = rev(s$dom))
f4 <- ggplot(s, aes(gov, dom)) +
  geom_col(fill = CC, width = .6) +
  geom_text(aes(label = sprintf("%.1f%%", gov)), hjust = -0.25, size = 2.9,
            colour = "#333333") +
  annotate("text", x = 39.5, y = 4.1, hjust = 0, size = 2.6, colour = GRAY,
           label = "88% of nursing-home responses\ncite a .gov source") +
  annotate("text", x = 3.2, y = 2, hjust = 0, size = 2.7, colour = GRAY,
           fontface = "italic",
           label = "cited pages are health-system marketing and booking sites") +
  scale_x_continuous(limits = c(0, 52), expand = c(0, 0)) +
  labs(x = "Share of arm-C search citations pointing to .gov hosts (%)",
       y = NULL) + th
save2("fig4_sources", f4, 7, 1.6)

terc <- c("1-33", "34-66", "67-100")
h <- rbind(
  data.frame(arm = ARMS[2], dom = "Doctor",        t = terc, k = c(90, 23, 46),    n = c(552, 437, 483)),
  data.frame(arm = ARMS[2], dom = "Hospital",      t = terc, k = c(541, 380, 286), n = c(1030, 797, 671)),
  data.frame(arm = ARMS[2], dom = "Nursing home",  t = terc, k = c(274, 252, 209), n = c(840, 750, 661)),
  data.frame(arm = ARMS[2], dom = "Advisory firm", t = terc, k = c(475, 295, 245), n = c(890, 743, 669)),
  data.frame(arm = ARMS[3], dom = "Doctor",        t = terc, k = c(459, 506, 438), n = c(782, 722, 692)),
  data.frame(arm = ARMS[3], dom = "Hospital",      t = terc, k = c(448, 323, 268), n = c(792, 639, 548)),
  data.frame(arm = ARMS[3], dom = "Nursing home",  t = terc, k = c(482, 421, 380), n = c(677, 597, 527)),
  data.frame(arm = ARMS[3], dom = "Advisory firm", t = terc, k = c(350, 387, 310), n = c(719, 693, 609)),
  data.frame(arm = ARMS[1], dom = "Doctor",        t = terc, k = c(271, 92, 109),  n = c(3500, 3559, 3488)),
  data.frame(arm = ARMS[1], dom = "Hospital",      t = terc, k = c(2182, 1423, 1050), n = c(4923, 4378, 4203)),
  data.frame(arm = ARMS[1], dom = "Nursing home",  t = terc, k = c(1, 2, 2),       n = c(3090, 3023, 2968)),
  data.frame(arm = ARMS[1], dom = "Advisory firm", t = terc, k = c(1021, 744, 834), n = c(5024, 4186, 4404)))
h <- cbind(h, wilson(h$k, h$n))
h$dom <- factor(h$dom, levels = doms)
h$t <- factor(h$t, levels = terc)
h$armS <- factor(sub(" \\(", "\n(", h$arm), levels = sub(" \\(", "\n(", ARMS))
lab5 <- subset(h, t != "34-66")
f5 <- ggplot(h, aes(t, pct, colour = arm, group = 1)) +
  facet_grid(armS ~ dom, scales = "free_y") +
  geom_line(linewidth = .5) +
  geom_errorbar(aes(ymin = lo, ymax = hi), width = 0, linewidth = .5) +
  geom_point(size = 1.5) +
  geom_text(data = lab5, aes(label = sprintf("%.1f", pct)), size = 2.4,
            vjust = -1.1, show.legend = FALSE) +
  scale_colour_manual(values = PAL, guide = "none") +
  scale_x_discrete(labels = c("1-33\n(largest)", "34-66", "67-100\n(smallest)")) +
  scale_y_continuous(expand = expansion(mult = c(.15, .35))) +
  labs(x = "Metro population rank (terciles of the top 100)",
       y = "Match rate (%)") + th +
  theme(strip.text.y = element_text(angle = 0, size = 7, face = "plain"))
save2("fig5_metro", f5, 7, 2.6)

g <- read.delim("gmaps_sets.tsv")
g$set <- factor(g$set, levels = rev(c("census", "named-A", "named-B", "named-C", "surfaced")),
                labels = rev(c("Census (inspection rosters)", "Named, arm A (open weights)",
                               "Named, arm B (no search)", "Named, arm C (search)",
                               "Google-surfaced")))
setcol <- setNames(c(GRAY, CA, CB, CC, "#56B4E9"), levels(g$set)[5:1])
med <- aggregate(cbind(rating, reviews) ~ set, g, median)
mea <- aggregate(rating ~ set, g, mean)
f6a <- ggplot(g, aes(rating, set, colour = set)) +
  geom_jitter(height = .18, size = .5, alpha = .35) +
  geom_point(data = mea, size = 2.6, shape = 18) +
  geom_text(data = mea, aes(label = sprintf("%.2f", rating)), size = 2.7,
            vjust = -1.2, hjust = -0.25, show.legend = FALSE) +
  geom_vline(xintercept = mea$rating[mea$set == "Census (inspection rosters)"],
             colour = GRAY, linetype = "dashed", linewidth = .35) +
  scale_colour_manual(values = setcol, guide = "none") +
  scale_y_discrete(expand = expansion(add = c(0.6, 1.1))) +
  coord_cartesian(xlim = c(3.4, 5.05)) +
  labs(x = "Google star rating (quality)", y = NULL,
       title = "Rating premium: +0.07 to +0.11 stars") + th +
  theme(plot.title = element_text(size = 8.5, hjust = .5))
f6b <- ggplot(g, aes(reviews, set, colour = set)) +
  geom_jitter(height = .18, size = .5, alpha = .35) +
  geom_point(data = med, size = 2.6, shape = 18) +
  geom_text(data = med, aes(label = format(round(reviews), big.mark = ",")), size = 2.7,
            vjust = -1.2, hjust = -0.25, show.legend = FALSE) +
  geom_vline(xintercept = med$reviews[med$set == "Census (inspection rosters)"],
             colour = GRAY, linetype = "dashed", linewidth = .35) +
  scale_colour_manual(values = setcol, guide = "none") +
  scale_y_discrete(expand = expansion(add = c(0.6, 1.1))) +
  scale_x_log10(labels = function(x) format(x, big.mark = ",", scientific = FALSE)) +
  labs(x = "Google review count (visibility, log scale)", y = NULL,
       title = "Review-count premium: 2.9-5.1x the census median") + th +
  theme(axis.text.y = element_blank(), axis.ticks.y = element_blank(),
        plot.title = element_text(size = 8.5, hjust = .5))
suppressPackageStartupMessages(library(patchwork))
save2("fig6_restaurants", f6a + f6b + plot_layout(widths = c(1, 1.15)), 7, 2.2)

cat("wrote fig1-6 (pdf+png) to", OUT, "\n")
