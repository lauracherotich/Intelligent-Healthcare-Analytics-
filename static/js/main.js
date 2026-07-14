// ==========================================
// Intelligent Healthcare Dashboard JS Logic
// ==========================================

document.addEventListener("DOMContentLoaded", () => {
    // State management
    let activeFilters = {
        disease: "",
        age_group: "",
        gender: "",
        severity: ""
    };
    
    // Store chart instances to update or destroy them cleanly
    let charts = {};

    // Navigation and View Management
    const navLinks = document.querySelectorAll(".nav-link");
    const contentSections = document.querySelectorAll(".content-section");
    const pageTitle = document.getElementById("page-title");
    const pageSubtitle = document.getElementById("page-subtitle");
    const globalFilters = document.getElementById("global-filters");

    const pageMeta = {
        dashboard: {
            title: "Overview Dashboard",
            subtitle: "Descriptive statistics and demographic breakdowns",
            showFilters: true
        },
        diagnostics: {
            title: "Diagnostic Analytics",
            subtitle: "Correlation matrices and statistical relationship indicators",
            showFilters: true
        },
        predictor: {
            title: "Clinical Risk Predictor",
            subtitle: "Machine learning classification for patient length of stay risk",
            showFilters: false
        },
        forecaster: {
            title: "Admissions Demand Forecaster",
            subtitle: "ARIMA and Linear Regression time-series predictive modeling",
            showFilters: false
        },
        ingest: {
            title: "Dataset Ingest Module",
            subtitle: "Clean, process, and import clinical datasets",
            showFilters: false
        }
    };

    navLinks.forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            const target = link.getAttribute("data-target");
            
            // Toggle active link
            navLinks.forEach(l => l.classList.remove("active"));
            link.classList.add("active");
            
            // Toggle view sections
            contentSections.forEach(section => {
                section.classList.remove("active");
                if (section.id === `view-${target}`) {
                    section.classList.add("active");
                }
            });
            
            // Update titles & filters visibility
            const meta = pageMeta[target];
            if (meta) {
                pageTitle.textContent = meta.title;
                pageSubtitle.textContent = meta.subtitle;
                if (meta.showFilters) {
                    globalFilters.classList.remove("hidden");
                } else {
                    globalFilters.classList.add("hidden");
                }
            }
            
            // Load view-specific data
            handleViewLoad(target);
        });
    });

    function handleViewLoad(viewName) {
        if (viewName === "dashboard" || viewName === "diagnostics") {
            fetchStats();
        } else if (viewName === "forecaster") {
            fetchForecast();
        }
    }

    // Initialize dropdown filters
    function initFilters() {
        fetch("/api/filters")
            .then(res => res.json())
            .then(data => {
                if (data.error) return console.error(data.error);
                
                populateSelect("filter-disease", data.diseases, "All Diseases");
                populateSelect("filter-age", data.age_groups, "All Ages");
                populateSelect("filter-gender", data.genders, "All Genders");
                populateSelect("filter-severity", data.severities, "All Severities");
            })
            .catch(err => console.error("Error fetching filters:", err));
    }

    function populateSelect(id, list, defaultText) {
        const select = document.getElementById(id);
        select.innerHTML = `<option value="">${defaultText}</option>`;
        list.forEach(val => {
            const opt = document.createElement("option");
            opt.value = val;
            opt.textContent = val;
            select.appendChild(opt);
        });
    }

    // Set up filter change listeners
    const filterSelects = document.querySelectorAll(".filter-select");
    filterSelects.forEach(select => {
        select.addEventListener("change", () => {
            const key = select.id.replace("filter-", "").replace("age", "age_group");
            activeFilters[key] = select.value;
            fetchStats();
        });
    });

    document.getElementById("btn-clear-filters").addEventListener("click", () => {
        filterSelects.forEach(select => select.value = "");
        activeFilters = { disease: "", age_group: "", gender: "", severity: "" };
        fetchStats();
    });

    // Stats Fetching & Chart Rendering
    function fetchStats() {
        // Build query string
        const params = new URLSearchParams();
        if (activeFilters.disease) params.append("disease", activeFilters.disease);
        if (activeFilters.age_group) params.append("age_group", activeFilters.age_group);
        if (activeFilters.gender) params.append("gender", activeFilters.gender);
        if (activeFilters.severity) params.append("severity", activeFilters.severity);
        
        // Show loading state for KPIs
        document.querySelectorAll(".kpi-value").forEach(el => el.textContent = "...");
        
        fetch(`/api/stats?${params.toString()}`)
            .then(res => res.json())
            .then(data => {
                if (data.error) {
                    console.error(data.error);
                    return;
                }
                
                // Update KPI Cards
                document.getElementById("kpi-patients").textContent = Number(data.kpis.total_patients).toLocaleString();
                document.getElementById("kpi-stay").textContent = `${data.kpis.avg_stay} days`;
                document.getElementById("kpi-cost").textContent = `Ksh ${Number(data.kpis.avg_cost.toFixed(2)).toLocaleString()}`;
                document.getElementById("kpi-disease").textContent = data.kpis.top_disease;
                
                // Render dashboard charts if they exist in active view
                if (document.getElementById("view-dashboard").classList.contains("active")) {
                    renderDashboardCharts(data);
                } else if (document.getElementById("view-diagnostics").classList.contains("active")) {
                    renderDiagnosticCharts(data);
                }
            })
            .catch(err => console.error("Error loading statistics:", err));
    }

    // Chart Options Helpers
    const baseChartOptions = {
        theme: { mode: 'dark' },
        chart: {
            background: 'transparent',
            foreColor: '#94a3b8',
            fontFamily: 'Outfit, sans-serif',
            toolbar: { show: false }
        },
        grid: {
            borderColor: 'rgba(255, 255, 255, 0.05)',
        },
        stroke: { curve: 'smooth' }
    };

    function renderDashboardCharts(data) {
        // 1. Disease distribution Chart (Horizontal Bar)
        const diseaseNames = data.disease_dist.map(d => d.disease);
        const diseaseCounts = data.disease_dist.map(d => d.count);
        
        if (charts.disease) charts.disease.destroy();
        charts.disease = new ApexCharts(document.getElementById("chart-disease-dist"), {
            ...baseChartOptions,
            chart: { ...baseChartOptions.chart, type: 'bar', height: 320 },
            plotOptions: {
                bar: {
                    horizontal: true,
                    borderRadius: 6,
                    barHeight: '65%'
                }
            },
            colors: ['#6366f1'],
            series: [{ name: 'Patients', data: diseaseCounts }],
            xaxis: { categories: diseaseNames },
            tooltip: { theme: 'dark' }
        });
        charts.disease.render();

        // 2. Gender distribution Chart (Donut)
        const genderLabels = data.gender_dist.map(g => g.gender);
        const genderCounts = data.gender_dist.map(g => g.count);
        
        if (charts.gender) charts.gender.destroy();
        charts.gender = new ApexCharts(document.getElementById("chart-gender-dist"), {
            ...baseChartOptions,
            chart: { ...baseChartOptions.chart, type: 'donut', height: 320 },
            labels: genderLabels,
            series: genderCounts,
            colors: ['#6366f1', '#10b981', '#ef4444'],
            legend: { position: 'bottom' }
        });
        charts.gender.render();

        // 3. Age Group distribution Chart (Vertical Bar)
        const ageLabels = data.age_dist.map(a => a.age_group);
        const ageCounts = data.age_dist.map(a => a.count);
        
        if (charts.age) charts.age.destroy();
        charts.age = new ApexCharts(document.getElementById("chart-age-dist"), {
            ...baseChartOptions,
            chart: { ...baseChartOptions.chart, type: 'bar', height: 280 },
            plotOptions: { bar: { borderRadius: 4, columnWidth: '50%' } },
            colors: ['#10b981'],
            series: [{ name: 'Patients', data: ageCounts }],
            xaxis: { categories: ageLabels }
        });
        charts.age.render();

        // 4. Admission Type distribution Chart (Vertical Bar)
        const admLabels = data.admission_types.map(a => a.admission_type);
        const admCounts = data.admission_types.map(a => a.count);
        
        if (charts.admission) charts.admission.destroy();
        charts.admission = new ApexCharts(document.getElementById("chart-admission-type"), {
            ...baseChartOptions,
            chart: { ...baseChartOptions.chart, type: 'bar', height: 280 },
            plotOptions: { bar: { borderRadius: 4, columnWidth: '50%' } },
            colors: ['#f59e0b'],
            series: [{ name: 'Patients', data: admCounts }],
            xaxis: { categories: admLabels }
        });
        charts.admission.render();
    }

    function renderDiagnosticCharts(data) {
        // Scatter Plot: Stay vs Cost colored by Risk Category
        const scatterSeries = {
            'High': [],
            'Medium': [],
            'Low': []
        };
        
        data.scatter_data.forEach(pt => {
            const risk = pt.risk || 'Low';
            if (scatterSeries[risk]) {
                scatterSeries[risk].push([pt.stay, pt.cost]);
            }
        });
        
        const seriesData = [
            { name: 'High Risk (Long Stay)', data: scatterSeries['High'] },
            { name: 'Medium Risk (Average Stay)', data: scatterSeries['Medium'] },
            { name: 'Low Risk (Short Stay)', data: scatterSeries['Low'] }
        ];

        if (charts.scatter) charts.scatter.destroy();
        charts.scatter = new ApexCharts(document.getElementById("chart-scatter-cost"), {
            ...baseChartOptions,
            chart: { ...baseChartOptions.chart, type: 'scatter', height: 380 },
            series: seriesData,
            colors: ['#ef4444', '#f59e0b', '#10b981'],
            xaxis: {
                title: { text: 'Length of Stay (Days)' },
                tickAmount: 10
            },
            yaxis: {
                title: { text: 'Treatment Cost (Ksh)' },
                labels: {
                    formatter: (v) => `Ksh ${Number(v.toFixed(0)).toLocaleString()}`
                }
            },
            tooltip: {
                shared: false,
                intersect: true,
                y: {
                    formatter: (v) => `Ksh ${Number(v.toFixed(2)).toLocaleString()}`
                }
            }
        });
        charts.scatter.render();
    }

    // Predictive Clinical Assessment Inference Form
    const riskForm = document.getElementById("risk-form");
    const resultPlaceholder = document.getElementById("result-placeholder");
    const resultContent = document.getElementById("result-content");
    const predictedRiskBadge = document.getElementById("predicted-risk-badge");

    riskForm.addEventListener("submit", (e) => {
        e.preventDefault();
        
        const age = document.getElementById("pred-age").value;
        const gender = document.getElementById("pred-gender").value;
        const cost = document.getElementById("pred-cost").value;
        const severity = document.getElementById("pred-severity").value;
        const btnAssess = document.getElementById("btn-assess");
        
        btnAssess.textContent = "Processing Machine Learning Inference...";
        btnAssess.disabled = true;
        
        fetch("/api/predict", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                age_group: age,
                Gender: gender,
                Treatment_Cost: cost,
                apr_severity_of_illness_description: severity
            })
        })
            .then(res => res.json())
            .then(data => {
                btnAssess.textContent = "Run Machine Learning Assessment";
                btnAssess.disabled = false;
                
                if (data.error) {
                    alert("Error running inference: " + data.error);
                    return;
                }
                
                // Show Result Panel
                resultPlaceholder.classList.add("hidden");
                resultContent.classList.remove("hidden");
                
                // Set Badge Risk Category
                predictedRiskBadge.textContent = data.prediction.toUpperCase();
                predictedRiskBadge.className = "risk-badge " + data.prediction.toLowerCase();
                
                // Update progress percentages
                updateConfidenceBar("high", data.probabilities.High);
                updateConfidenceBar("medium", data.probabilities.Medium);
                updateConfidenceBar("low", data.probabilities.Low);
                
                // Feature Importances
                renderFeatureImportances(data.feature_importances);
            })
            .catch(err => {
                btnAssess.textContent = "Run Machine Learning Assessment";
                btnAssess.disabled = false;
                console.error("Predict API Error:", err);
                alert("Server request failed.");
            });
    });

    function updateConfidenceBar(type, pct) {
        document.getElementById(`prob-val-${type}`).textContent = `${pct}%`;
        document.getElementById(`prob-fill-${type}`).style.width = `${pct}%`;
    }

    function renderFeatureImportances(importances) {
        const categories = Object.keys(importances);
        const values = Object.values(importances);
        
        if (charts.importance) charts.importance.destroy();
        charts.importance = new ApexCharts(document.getElementById("chart-feature-importance"), {
            ...baseChartOptions,
            chart: {
                ...baseChartOptions.chart,
                type: 'bar',
                height: 160,
                sparkline: { enabled: true }
            },
            plotOptions: {
                bar: {
                    horizontal: true,
                    borderRadius: 4,
                    barHeight: '55%'
                }
            },
            colors: ['#6366f1'],
            series: [{ name: 'Importance %', data: values }],
            xaxis: { categories: categories },
            tooltip: {
                enabled: true,
                theme: 'dark',
                y: { formatter: (v) => `${v}%` }
            }
        });
        charts.importance.render();
    }

    // Time-Series Admissions Demand Forecasting
    function fetchForecast() {
        const statusBadge = document.getElementById("forecasting-status");
        statusBadge.textContent = "Loading projections...";
        
        fetch("/api/forecast")
            .then(res => res.json())
            .then(data => {
                if (data.error) {
                    statusBadge.textContent = "Forecasting model failed";
                    return console.error(data.error);
                }
                
                statusBadge.textContent = data.arima_success ? "Fitted ARIMA (1,1,1)" : "Extrapolated Trend (statsmodels missing)";
                
                renderForecastChart(data);
                renderForecastTable(data);
            })
            .catch(err => {
                statusBadge.textContent = "Failed to load forecast";
                console.error("Forecast API Error:", err);
            });
    }

    function renderForecastChart(data) {
        const histPeriods = data.historical_periods;
        const histAdmissions = data.historical_admissions;
        const forePeriods = data.forecast_periods;
        const lrFore = data.lr_forecast;
        const arimaFore = data.arima_forecast;
        
        // Construct full categories and series paths
        // Categories = Hist dates + Forecast dates
        const allCategories = [...histPeriods, ...forePeriods];
        
        // Historic Series needs nulls for forecast periods
        const histSeriesData = [...histAdmissions, ...Array(forePeriods.length).fill(null)];
        
        // Forecast series needs to connect to the last historical point
        const lastHistVal = histAdmissions[histAdmissions.length - 1];
        
        const lrSeriesData = [...Array(histAdmissions.length - 1).fill(null), lastHistVal, ...lrFore];
        const arimaSeriesData = [...Array(histAdmissions.length - 1).fill(null), lastHistVal, ...arimaFore];

        if (charts.forecast) charts.forecast.destroy();
        charts.forecast = new ApexCharts(document.getElementById("chart-admissions-forecast"), {
            ...baseChartOptions,
            chart: { ...baseChartOptions.chart, type: 'line', height: 380 },
            stroke: {
                width: [3, 2, 2],
                dashArray: [0, 5, 5]
            },
            colors: ['#6366f1', '#f59e0b', '#10b981'],
            series: [
                { name: 'Historical Admissions', data: histSeriesData },
                { name: 'Linear Regression Forecast', data: lrSeriesData },
                { name: 'ARIMA Forecast', data: arimaSeriesData }
            ],
            xaxis: {
                categories: allCategories,
                labels: {
                    formatter: (v) => {
                        if (!v) return "";
                        const date = new Date(v);
                        return date.toLocaleDateString("en-US", { month: "short", year: "2-digit" });
                    }
                }
            },
            yaxis: {
                labels: { formatter: (v) => Number(v.toFixed(0)).toLocaleString() }
            },
            tooltip: {
                theme: 'dark',
                x: { show: true }
            }
        });
        charts.forecast.render();
    }

    function renderForecastTable(data) {
        const tbody = document.getElementById("forecast-table-body");
        tbody.innerHTML = "";
        
        const forePeriods = data.forecast_periods;
        const lrFore = data.lr_forecast;
        const arimaFore = data.arima_forecast;
        
        for (let i = 0; i < forePeriods.length; i++) {
            const tr = document.createElement("tr");
            
            // Format period
            const pDate = new Date(forePeriods[i]);
            const periodStr = pDate.toLocaleDateString("en-US", { month: "long", year: "numeric" });
            
            // Calculate trend direction relative to previous forecast point
            let trendSymbol = "➖ Stable";
            if (i > 0) {
                const prev = arimaFore[i-1];
                const curr = arimaFore[i];
                if (curr > prev) trendSymbol = "📈 Increasing";
                else if (curr < prev) trendSymbol = "📉 Decreasing";
            }
            
            tr.innerHTML = `
                <td><strong>${periodStr}</strong></td>
                <td>Ksh ${Number(lrFore[i].toFixed(0)).toLocaleString()} patients</td>
                <td>Ksh ${Number(arimaFore[i].toFixed(0)).toLocaleString()} patients</td>
                <td><span class="trend-badge">${trendSymbol}</span></td>
            `;
            tbody.appendChild(tr);
        }
    }

    // Drag-and-Drop Ingest File Upload
    const dropZone = document.getElementById("drop-zone");
    const fileInput = document.getElementById("file-input");
    const fileDetailsPanel = document.getElementById("file-details-panel");
    const selectedFileName = document.getElementById("selected-file-name");
    const selectedFileSize = document.getElementById("selected-file-size");
    const btnUploadFile = document.getElementById("btn-upload-file");
    const uploadProgressContainer = document.getElementById("upload-progress-container");
    const uploadProgressFill = document.getElementById("upload-progress-fill");
    const uploadProgressStatus = document.getElementById("upload-progress-status");
    const uploadSuccessAlert = document.getElementById("upload-alert-success");
    const uploadErrorAlert = document.getElementById("upload-alert-error");
    
    let fileToUpload = null;

    dropZone.addEventListener("click", () => fileInput.click());

    fileInput.addEventListener("change", (e) => {
        handleFileSelect(e.target.files[0]);
    });

    dropZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropZone.classList.add("dragover");
    });

    dropZone.addEventListener("dragleave", () => {
        dropZone.classList.remove("dragover");
    });

    dropZone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropZone.classList.remove("dragover");
        handleFileSelect(e.dataTransfer.files[0]);
    });

    function handleFileSelect(file) {
        if (!file) return;
        
        if (!file.name.endsWith(".csv")) {
            alert("Please upload a standard .csv format file.");
            return;
        }
        
        fileToUpload = file;
        selectedFileName.textContent = file.name;
        selectedFileSize.textContent = `${(file.size / 1024).toFixed(1)} KB`;
        
        fileDetailsPanel.classList.remove("hidden");
        uploadSuccessAlert.classList.add("hidden");
        uploadErrorAlert.classList.add("hidden");
    }

    btnUploadFile.addEventListener("click", () => {
        if (!fileToUpload) return;
        
        // Hide panel, show progress bar
        fileDetailsPanel.classList.add("hidden");
        uploadProgressContainer.classList.remove("hidden");
        uploadProgressFill.style.width = "20%";
        uploadProgressStatus.textContent = "Uploading file to server...";
        
        const formData = new FormData();
        formData.append("file", fileToUpload);
        
        fetch("/api/upload", {
            method: "POST",
            body: formData
        })
            .then(async res => {
                uploadProgressFill.style.width = "80%";
                uploadProgressStatus.textContent = "Dataset uploaded. Cleaning pipeline running... (this might take a moment)";
                const data = await res.json();
                if (!res.ok) throw new Error(data.error || "Ingestion failed");
                return data;
            })
            .then(data => {
                uploadProgressFill.style.width = "100%";
                uploadProgressContainer.classList.add("hidden");
                uploadSuccessAlert.classList.remove("hidden");
                uploadSuccessAlert.innerHTML = `<strong>Success!</strong> Ingested <strong>${data.rows_imported.toLocaleString()}</strong> clean records. Dashboard models, indexes, and filters rebuilt!`;
                
                // Clear selection
                fileToUpload = null;
                fileInput.value = "";
                
                // Reload dashboard state
                initFilters();
                fetchStats();
            })
            .catch(err => {
                uploadProgressContainer.classList.add("hidden");
                uploadErrorAlert.classList.remove("hidden");
                uploadErrorAlert.innerHTML = `<strong>Error during Ingestion:</strong> ${err.message}`;
                console.error("Upload Error:", err);
            });
    });

    // Start App Inits
    initFilters();
    fetchStats();
});
