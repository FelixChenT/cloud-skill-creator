# Figures for the marp-um smoke-test deck: run from this folder with
#   Rscript make_figures.R
set.seed(615)
x <- rexp(40, rate = 1)                       # one sample, n = 40
boot <- replicate(2000, mean(sample(x, replace = TRUE)))

png("images/bootstrap_means.png", width = 1200, height = 1500, res = 200)
par(mar = c(4.5, 4.5, 1, 1), cex.lab = 1.3, cex.axis = 1.1)
hist(boot, breaks = 40, col = "#9fb3c8", border = "white",
     main = "", xlab = "bootstrap sample mean", ylab = "count")
abline(v = mean(x), lwd = 3, col = "#00274c")
dev.off()

png("images/sample_scatter.png", width = 1600, height = 900, res = 200)
par(mar = c(4.5, 4.5, 1, 1), cex.lab = 1.3, cex.axis = 1.1)
u <- runif(60, 0, 10)
plot(u, 2 + 0.5 * u + rnorm(60), pch = 19, col = "#00274c",
     xlab = "x", ylab = "y")
abline(2, 0.5, lwd = 3, col = "#c48a00")
dev.off()
