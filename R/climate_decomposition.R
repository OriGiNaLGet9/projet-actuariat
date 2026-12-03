args <- commandArgs(trailingOnly = TRUE)

input_file <- if (length(args) >= 1) {
  args[[1]]
} else {
  file.path("..", "Bases_de_données", "QUOT_SIM2_latest-2.csv")
}
output_dir <- if (length(args) >= 2) {
  args[[2]]
} else {
  file.path("..", "Bases_de_données", "resultats_arima")
}

variable <- "T"
seasonal_period <- 7

if (!requireNamespace("forecast", quietly = TRUE)) {
  stop("Package 'forecast' is required. Install it with install.packages('forecast').")
}
if (!file.exists(input_file)) {
  stop("Input file not found: ", input_file)
}

data <- read.csv(
  input_file,
  sep = ";",
  dec = ".",
  stringsAsFactors = FALSE,
  na.strings = c("", "NA")
)

required_columns <- c("DATE", variable)
missing_columns <- setdiff(required_columns, names(data))
if (length(missing_columns) > 0) {
  stop("Missing required column(s): ", paste(missing_columns, collapse = ", "))
}

dates <- as.Date(as.character(data$DATE), format = "%Y%m%d")
if (anyNA(dates)) {
  stop("Some DATE values could not be parsed using the YYYYMMDD format.")
}

values <- suppressWarnings(as.numeric(as.character(data[[variable]])))
if (all(is.na(values))) {
  stop("Column ", variable, " contains no numeric values.")
}

observations <- data.frame(date = dates, value = values)
daily <- aggregate(
  value ~ date,
  data = observations,
  FUN = function(x) {
    if (all(is.na(x))) NA_real_ else mean(x, na.rm = TRUE)
  }
)
daily <- daily[order(daily$date), ]
daily <- daily[!is.na(daily$value), ]
rownames(daily) <- NULL

if (nrow(daily) < 2 * seasonal_period) {
  stop(
    "At least ", 2 * seasonal_period,
    " valid daily observations are needed for a period of ",
    seasonal_period, " days."
  )
}

expected_dates <- seq(min(daily$date), max(daily$date), by = "day")
missing_dates <- setdiff(expected_dates, daily$date)
if (length(missing_dates) > 0) {
  stop(
    "The aggregated series has missing days (for example: ",
    format(missing_dates[[1]], "%Y-%m-%d"),
    "). Resolve these gaps before fitting a regular daily time series."
  )
}

series <- ts(daily$value, frequency = seasonal_period)
stl_fit <- stats::stl(series, s.window = "periodic", robust = TRUE)
trend <- as.numeric(stl_fit$time.series[, "trend"])
seasonal <- as.numeric(stl_fit$time.series[, "seasonal"])
remainder <- as.numeric(stl_fit$time.series[, "remainder"])

arima_fit <- forecast::auto.arima(
  ts(remainder, frequency = seasonal_period),
  seasonal = TRUE,
  stepwise = TRUE,
  approximation = FALSE,
  allowdrift = FALSE,
  max.order = 5
)

remainder_fitted <- as.numeric(stats::fitted(arima_fit))
remainder_fitted[!is.finite(remainder_fitted)] <- 0
noise <- remainder - remainder_fitted
estimated_signal <- trend + seasonal + remainder_fitted

results <- data.frame(
  date = daily$date,
  observed_mean = daily$value,
  trend = trend,
  weekly_seasonality = seasonal,
  stl_remainder = remainder,
  arima_fitted_remainder = remainder_fitted,
  estimated_signal = estimated_signal,
  noise = noise
)

dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
utils::write.csv(
  results,
  file = file.path(output_dir, paste0("decomposition_", variable, ".csv")),
  row.names = FALSE,
  na = ""
)

model_summary <- c(
  paste("Variable:", variable),
  paste("Spatial aggregation: daily mean across all coordinates"),
  paste("Period:", seasonal_period, "days"),
  paste("Observations:", nrow(daily)),
  paste("Date range:", format(min(daily$date)), "to", format(max(daily$date))),
  "",
  "STL decomposition:",
  "trend + weekly_seasonality + stl_remainder",
  "",
  "ARIMA model fitted to the STL remainder:",
  capture.output(print(arima_fit)),
  "",
  paste("AICc:", arima_fit$aicc)
)
writeLines(model_summary, file.path(output_dir, "resume_modele.txt"))

grDevices::png(
  filename = file.path(output_dir, paste0("decomposition_", variable, ".png")),
  width = 1200,
  height = 900,
  res = 120
)
old_par <- graphics::par(mfrow = c(4, 1), mar = c(3, 4, 2, 1))
graphics::plot(
  daily$date, daily$value,
  type = "l", xlab = "", ylab = variable,
  main = paste("Moyenne quotidienne de", variable, "sur toutes les coordonnées")
)
graphics::plot(
  daily$date, trend,
  type = "l", xlab = "", ylab = "Tendance",
  main = "Tendance estimee (STL)"
)
graphics::plot(
  daily$date, seasonal,
  type = "l", xlab = "", ylab = "Saison",
  main = paste("Composante saisonniere (periode", seasonal_period, "jours)")
)
graphics::plot(
  daily$date, noise,
  type = "l", xlab = "Date", ylab = "Bruit",
  main = "Innovations apres ajustement ARIMA du residu STL"
)
graphics::par(old_par)
grDevices::dev.off()

message("Decomposition complete. Results written to: ", output_dir)