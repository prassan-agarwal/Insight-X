class SalesAnalyticsApp {
    constructor() {
        this.currentData = null;
        this.analysisResults = {};
        this.currentChart = null;
        this.currentNetworkChart = null;
        this.currentClusterChart = null;
        
        this.initializeEventListeners();
    }

    initializeEventListeners() {
        // File upload
        const uploadZone = document.getElementById('upload-zone');
        const fileInput = document.getElementById('file-input');

        uploadZone.addEventListener('click', () => fileInput.click());
        uploadZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadZone.classList.add('dragover');
        });
        uploadZone.addEventListener('dragleave', () => {
            uploadZone.classList.remove('dragover');
        });
        uploadZone.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadZone.classList.remove('dragover');
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                this.handleFileUpload(files[0]);
            }
        });

        fileInput.addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                this.handleFileUpload(e.target.files[0]);
            }
        });

        // Tab switching
        document.querySelectorAll('.tab-button').forEach(button => {
            button.addEventListener('click', (e) => {
                this.switchTab(e.target.dataset.tab);
            });
        });

        document.querySelectorAll('.results-tab-button').forEach(button => {
            button.addEventListener('click', (e) => {
                this.switchResultsTab(e.target.dataset.resultsTab);
            });
        });

        // Analysis buttons
        document.getElementById('run-prediction').addEventListener('click', () => this.runPrediction());
        document.getElementById('run-association').addEventListener('click', () => this.runAssociation());
        document.getElementById('run-clustering').addEventListener('click', () => this.runClustering());

        // AI Assistant
        document.getElementById('ai-assistant-btn').addEventListener('click', () => this.openAIAssistant());
        document.getElementById('close-ai-modal').addEventListener('click', () => this.closeAIAssistant());
        document.getElementById('send-ai-message').addEventListener('click', () => this.sendAIMessage());
        
        // Enter key for AI chat
        document.getElementById('ai-chat-input').addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendAIMessage();
            }
        });

        // Close modal when clicking outside
        document.getElementById('ai-assistant-modal').addEventListener('click', (e) => {
            if (e.target.id === 'ai-assistant-modal') {
                this.closeAIAssistant();
            }
        });
    }

    // AI Assistant Methods
    openAIAssistant() {
        document.getElementById('ai-assistant-modal').classList.remove('hidden');
        document.getElementById('ai-chat-input').focus();
    }

    closeAIAssistant() {
        document.getElementById('ai-assistant-modal').classList.add('hidden');
    }

    async sendAIMessage() {
        const input = document.getElementById('ai-chat-input');
        const message = input.value.trim();
        
        if (!message) return;

        // Add user message to chat
        this.addChatMessage(message, 'user');
        input.value = '';

        // Show typing indicator
        this.showTypingIndicator();

        try {
            const response = await fetch('/ai/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    message: message,
                    current_data: this.currentData ? {
                        filename: this.currentData.filename,
                        row_count: this.currentData.row_count,
                        column_count: this.currentData.column_count,
                        analysis: this.currentData.analysis
                    } : null,
                    analysis_results: this.analysisResults
                })
            });

            const result = await response.json();
            
            // Remove typing indicator
            this.removeTypingIndicator();

            if (result.success) {
                this.addChatMessage(result.response, 'ai');
            } else {
                this.addChatMessage('Sorry, I encountered an error. Please try again.', 'ai');
            }
        } catch (error) {
            this.removeTypingIndicator();
            this.addChatMessage('Sorry, I am currently unavailable. Please try again later.', 'ai');
            console.error('AI Chat error:', error);
        }
    }

    addChatMessage(message, sender) {
        const messagesContainer = document.getElementById('ai-chat-messages');
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message`;
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        if (sender === 'user') {
            contentDiv.innerHTML = `<strong>You:</strong> ${this.escapeHtml(message)}`;
        } else {
            contentDiv.innerHTML = `<strong>AI Assistant:</strong> ${this.formatAIResponse(message)}`;
        }
        
        messageDiv.appendChild(contentDiv);
        messagesContainer.appendChild(messageDiv);
        
        // Scroll to bottom
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    showTypingIndicator() {
        const messagesContainer = document.getElementById('ai-chat-messages');
        const typingDiv = document.createElement('div');
        typingDiv.className = 'message ai-message';
        typingDiv.id = 'typing-indicator';
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'typing-indicator';
        contentDiv.innerHTML = `
            AI Assistant is thinking
            <span class="typing-dot"></span>
            <span class="typing-dot"></span>
            <span class="typing-dot"></span>
        `;
        
        typingDiv.appendChild(contentDiv);
        messagesContainer.appendChild(typingDiv);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    removeTypingIndicator() {
        const typingIndicator = document.getElementById('typing-indicator');
        if (typingIndicator) {
            typingIndicator.remove();
        }
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    formatAIResponse(text) {
        // Convert markdown-like formatting to HTML
        return text
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/\n/g, '<br>')
            .replace(/`(.*?)`/g, '<code>$1</code>');
    }

    async handleFileUpload(file) {
        if (!file.name.toLowerCase().endsWith('.csv')) {
            alert('Please upload a CSV file');
            return;
        }

        this.showLoading('Analyzing your data...');
        
        const formData = new FormData();
        formData.append('file', file);

        try {
            console.log('📤 Uploading file:', file.name);
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });

            console.log('📥 Response status:', response.status);
            
            const result = await response.json();
            console.log('📊 Response data:', result);

            if (result.success) {
                this.currentData = result;
                this.showDataOverview();
                this.populateAnalysisOptions();
                this.hideLoading();
                
                // Show success message
                this.showMessage('✅ File uploaded and analyzed successfully!', 'success');
            } else {
                throw new Error(result.error || 'Unknown error occurred during upload');
            }
        } catch (error) {
            this.hideLoading();
            console.error('❌ Upload error:', error);
            this.showMessage('❌ Error uploading file: ' + error.message, 'error');
        }
    }

    showDataOverview() {
        document.getElementById('upload-section').classList.add('hidden');
        document.getElementById('data-overview').classList.remove('hidden');
        document.getElementById('analysis-config').classList.remove('hidden');

        // Show data statistics
        const statsDiv = document.getElementById('data-stats');
        statsDiv.innerHTML = `
            <div class="stat-card">
                <div class="stat-value">${this.currentData.row_count.toLocaleString()}</div>
                <div class="stat-label">Total Rows</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${this.currentData.column_count}</div>
                <div class="stat-label">Total Columns</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${this.currentData.filename}</div>
                <div class="stat-label">File Name</div>
            </div>
        `;

        // Show data preview
        this.showDataPreview();
    }

    showDataPreview() {
        const headers = document.getElementById('preview-headers');
        const rows = document.getElementById('preview-rows');

        // Clear existing content
        headers.innerHTML = '';
        rows.innerHTML = '';

        // Add headers
        this.currentData.analysis.columns.forEach(col => {
            const th = document.createElement('th');
            th.textContent = col.name;
            th.title = `${col.detected_type} - ${col.unique_values} unique values`;
            headers.appendChild(th);
        });

        // Add sample rows (first 5 rows from sample data)
        const sampleData = [];
        const maxRows = 5;
        
        this.currentData.analysis.columns.forEach((col, colIndex) => {
            col.sample_data.forEach((value, rowIndex) => {
                if (rowIndex < maxRows) {
                    if (!sampleData[rowIndex]) sampleData[rowIndex] = [];
                    sampleData[rowIndex][colIndex] = value;
                }
            });
        });

        sampleData.forEach(rowData => {
            const tr = document.createElement('tr');
            rowData.forEach(cellData => {
                const td = document.createElement('td');
                td.textContent = cellData;
                tr.appendChild(td);
            });
            rows.appendChild(tr);
        });

        // Add message if no data
        if (sampleData.length === 0) {
            const tr = document.createElement('tr');
            const td = document.createElement('td');
            td.colSpan = this.currentData.analysis.columns.length;
            td.textContent = 'No data available for preview';
            td.style.textAlign = 'center';
            td.style.color = '#999';
            tr.appendChild(td);
            rows.appendChild(tr);
        }
    }

    populateAnalysisOptions() {
        const analysis = this.currentData.analysis;
        
        // Prediction options
        const targetSelect = document.getElementById('target-column');
        const dateSelect = document.getElementById('date-column');
        
        targetSelect.innerHTML = '';
        dateSelect.innerHTML = '<option value="">None</option>';
        
        analysis.suggestions.prediction.possible_targets.forEach(target => {
            const option = document.createElement('option');
            option.value = target;
            option.textContent = target;
            if (target === analysis.suggestions.prediction.recommended_target) {
                option.selected = true;
            }
            targetSelect.appendChild(option);
        });

        // Date columns
        analysis.columns.forEach(col => {
            if (col.detected_type === 'datetime') {
                const option = document.createElement('option');
                option.value = col.name;
                option.textContent = col.name;
                dateSelect.appendChild(option);
            }
        });

        // Association options
        const transactionSelect = document.getElementById('transaction-column');
        const productSelect = document.getElementById('product-column');
        
        transactionSelect.innerHTML = '';
        productSelect.innerHTML = '';
        
        const transactionCandidates = analysis.suggestions.association.transaction_id_candidates;
        const productCandidates = analysis.suggestions.association.product_candidates;
        
        if (transactionCandidates.length > 0) {
            transactionCandidates.forEach(col => {
                const option = document.createElement('option');
                option.value = col;
                option.textContent = col;
                transactionSelect.appendChild(option);
            });
        } else {
            // Fallback: use all categorical columns
            analysis.columns
                .filter(col => col.detected_type === 'categorical')
                .forEach(col => {
                    const option = document.createElement('option');
                    option.value = col.name;
                    option.textContent = col.name;
                    transactionSelect.appendChild(option);
                });
        }

        if (productCandidates.length > 0) {
            productCandidates.forEach(col => {
                const option = document.createElement('option');
                option.value = col;
                option.textContent = col;
                productSelect.appendChild(option);
            });
        } else {
            // Fallback: use all categorical columns
            analysis.columns
                .filter(col => col.detected_type === 'categorical')
                .forEach(col => {
                    const option = document.createElement('option');
                    option.value = col.name;
                    option.textContent = col.name;
                    productSelect.appendChild(option);
                });
        }

        // Clustering options
        const clusteringFeatures = document.getElementById('clustering-features');
        clusteringFeatures.innerHTML = '';
        
        const featureCandidates = analysis.suggestions.clustering.feature_candidates;
        
        if (featureCandidates.length > 0) {
            featureCandidates.slice(0, 10).forEach(col => { // Limit to 10 features
                const div = document.createElement('div');
                div.className = 'checkbox-item';
                div.innerHTML = `
                    <input type="checkbox" id="feature-${col}" value="${col}" checked>
                    <label for="feature-${col}">${col}</label>
                `;
                clusteringFeatures.appendChild(div);
            });
        } else {
            clusteringFeatures.innerHTML = '<p>No numeric features found for clustering.</p>';
        }
    }

    switchTab(tabName) {
        // Hide all tabs
        document.querySelectorAll('.tab-content').forEach(tab => {
            tab.classList.remove('active');
        });
        document.querySelectorAll('.tab-button').forEach(button => {
            button.classList.remove('active');
        });

        // Show selected tab
        document.getElementById(`${tabName}-tab`).classList.add('active');
        document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
    }

    switchResultsTab(tabName) {
        // Hide all result tabs
        document.querySelectorAll('.results-content').forEach(tab => {
            tab.classList.remove('active');
        });
        document.querySelectorAll('.results-tab-button').forEach(button => {
            button.classList.remove('active');
        });

        // Show selected result tab
        document.getElementById(tabName).classList.add('active');
        document.querySelector(`[data-results-tab="${tabName}"]`).classList.add('active');
    }

    async runPrediction() {
        const targetColumn = document.getElementById('target-column').value;
        const dateColumn = document.getElementById('date-column').value;

        if (!targetColumn) {
            this.showMessage('❌ Please select a target column for prediction', 'error');
            return;
        }

        this.showLoading('Running sales prediction...');

        try {
            const response = await fetch('/analyze/prediction', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    target_column: targetColumn,
                    date_column: dateColumn
                })
            });

            const results = await response.json();
            console.log('Prediction results:', results);

            if (results.error) {
                throw new Error(results.error);
            }

            this.analysisResults.prediction = results;
            this.showPredictionResults();
            this.hideLoading();
            this.showMessage('✅ Sales prediction completed successfully!', 'success');
        } catch (error) {
            this.hideLoading();
            console.error('Prediction error:', error);
            this.showMessage('❌ Error running prediction: ' + error.message, 'error');
        }
    }

    async runAssociation() {
        const transactionColumn = document.getElementById('transaction-column').value;
        const productColumn = document.getElementById('product-column').value;

        if (!transactionColumn || !productColumn) {
            this.showMessage('❌ Please select both transaction and product columns', 'error');
            return;
        }

        this.showLoading('Finding product associations...');

        try {
            const response = await fetch('/analyze/association', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    transaction_column: transactionColumn,
                    product_column: productColumn
                })
            });

            const results = await response.json();
            console.log('Association results:', results);

            if (results.error) {
                throw new Error(results.error);
            }

            this.analysisResults.association = results;
            this.showAssociationResults();
            this.hideLoading();
            this.showMessage('✅ Association analysis completed successfully!', 'success');
        } catch (error) {
            this.hideLoading();
            console.error('Association error:', error);
            this.showMessage('❌ Error finding associations: ' + error.message, 'error');
        }
    }

    async runClustering() {
        const featureCheckboxes = document.querySelectorAll('#clustering-features input[type="checkbox"]:checked');
        const featureColumns = Array.from(featureCheckboxes).map(cb => cb.value);

        if (featureColumns.length < 2) {
            this.showMessage('❌ Please select at least 2 features for clustering', 'error');
            return;
        }

        this.showLoading('Clustering products...');

        try {
            const response = await fetch('/analyze/clustering', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    feature_columns: featureColumns
                })
            });

            const results = await response.json();
            console.log('Clustering results:', results);

            if (results.error) {
                throw new Error(results.error);
            }

            this.analysisResults.clustering = results;
            this.showClusteringResults();
            this.hideLoading();
            this.showMessage('✅ Clustering completed successfully!', 'success');
        } catch (error) {
            this.hideLoading();
            console.error('Clustering error:', error);
            this.showMessage('❌ Error running clustering: ' + error.message, 'error');
        }
    }

    showPredictionResults() {
        document.getElementById('results-section').classList.remove('hidden');
        this.switchResultsTab('prediction-results');

        const results = this.analysisResults.prediction;
        
        // Show statistics
        const statsDiv = document.getElementById('prediction-stats');
        if (results.statistics) {
            statsDiv.innerHTML = `
                <div class="stat-item">
                    <div class="stat-value">${results.statistics.current_mean.toFixed(2)}</div>
                    <div class="stat-label">Average Value</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value">${results.statistics.growth_rate.toFixed(1)}%</div>
                    <div class="stat-label">Growth Rate</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value">${results.statistics.trend}</div>
                    <div class="stat-label">Trend</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value">${results.statistics.current_std.toFixed(2)}</div>
                    <div class="stat-label">Standard Deviation</div>
                </div>
            `;
        }

        // Show chart
        if (results.time_series) {
            this.renderPredictionChart(results.time_series);
        } else {
            document.getElementById('prediction-chart').innerHTML = 
                '<p style="text-align: center; padding: 50px; color: #666;">No time series data available for chart visualization.</p>';
        }
    }

    renderPredictionChart(timeSeriesData) {
        const ctx = document.getElementById('prediction-chart').getContext('2d');
        
        if (this.currentChart) {
            this.currentChart.destroy();
        }

        const historicalData = timeSeriesData.historical;
        const predictionData = timeSeriesData.predictions;
        const allDates = timeSeriesData.dates.concat(timeSeriesData.future_dates);
        const allData = historicalData.concat(predictionData);

        // Create datasets
        const historicalDataset = {
            label: 'Historical Data',
            data: historicalData.concat(Array(predictionData.length).fill(null)),
            borderColor: '#667eea',
            backgroundColor: 'rgba(102, 126, 234, 0.1)',
            tension: 0.4,
            fill: true,
            borderWidth: 2
        };

        const predictionDataset = {
            label: 'Predicted Data',
            data: Array(historicalData.length).fill(null).concat(predictionData),
            borderColor: '#764ba2',
            borderDash: [5, 5],
            backgroundColor: 'rgba(118, 75, 162, 0.1)',
            tension: 0.4,
            fill: true,
            borderWidth: 2
        };

        this.currentChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: allDates,
                datasets: [historicalDataset, predictionDataset]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: {
                        display: true,
                        text: 'Sales Prediction Over Time'
                    },
                    tooltip: {
                        mode: 'index',
                        intersect: false
                    }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: 'Time Period'
                        }
                    },
                    y: {
                        title: {
                            display: true,
                            text: 'Value'
                        },
                        beginAtZero: true
                    }
                },
                interaction: {
                    intersect: false,
                    mode: 'nearest'
                }
            }
        });
    }

    showAssociationResults() {
        document.getElementById('results-section').classList.remove('hidden');
        this.switchResultsTab('association-results');

        const rules = this.analysisResults.association;
        const rulesContainer = document.getElementById('association-rules');
        
        if (!rules || rules.length === 0) {
            rulesContainer.innerHTML = `
                <div class="error-message">
                    No significant association rules found. 
                    <br>Try adjusting the column selections or check your data format.
                    <br><br>Make sure you have:
                    <ul>
                        <li>Transaction IDs that group multiple products</li>
                        <li>Product names that appear in multiple transactions</li>
                    </ul>
                </div>
            `;
            
            // Hide network chart
            document.getElementById('network-chart').style.display = 'none';
            return;
        }

        if (Array.isArray(rules)) {
            rulesContainer.innerHTML = rules.map(rule => `
                <div class="rule-item">
                    <div class="rule-pattern">
                        <span class="rule-antecedents">${rule.antecedents.join(', ')}</span>
                        → 
                        <span class="rule-consequents">${rule.consequents.join(', ')}</span>
                    </div>
                    <div class="rule-metrics">
                        <span class="metric">Support: ${rule.support.toFixed(3)}</span>
                        <span class="metric">Confidence: ${rule.confidence.toFixed(3)}</span>
                        <span class="metric">Lift: ${rule.lift.toFixed(3)}</span>
                    </div>
                </div>
            `).join('');
        } else {
            rulesContainer.innerHTML = `<div class="error-message">${rules.error || 'Unexpected result format'}</div>`;
        }

        // Show network chart
        document.getElementById('network-chart').style.display = 'block';
        this.renderAssociationNetwork(Array.isArray(rules) ? rules : []);
    }

    renderAssociationNetwork(rules) {
        const ctx = document.getElementById('network-chart').getContext('2d');
        
        if (this.currentNetworkChart) {
            this.currentNetworkChart.destroy();
        }

        if (rules.length === 0) {
            // Create a placeholder message
            const chartContainer = document.getElementById('network-chart');
            chartContainer.innerHTML = '<p style="text-align: center; padding: 50px; color: #666;">No network data available for visualization.</p>';
            return;
        }

        // Simple scatter plot showing rule strength
        const supportValues = rules.map(rule => rule.support);
        const confidenceValues = rules.map(rule => rule.confidence);
        
        this.currentNetworkChart = new Chart(ctx, {
            type: 'scatter',
            data: {
                datasets: [{
                    label: 'Association Rules',
                    data: rules.map((rule, index) => ({
                        x: rule.support,
                        y: rule.confidence,
                        r: rule.lift * 5, // Bubble size based on lift
                        label: `${rule.antecedents.join(', ')} → ${rule.consequents.join(', ')}`
                    })),
                    backgroundColor: 'rgba(102, 126, 234, 0.6)',
                    borderColor: 'rgba(102, 126, 234, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: {
                        display: true,
                        text: 'Association Rules Strength'
                    },
                    tooltip: {
                        callbacks: {
                            label: (context) => {
                                const rule = rules[context.dataIndex];
                                return [
                                    `Rule: ${rule.antecedents.join(', ')} → ${rule.consequents.join(', ')}`,
                                    `Support: ${rule.support.toFixed(3)}`,
                                    `Confidence: ${rule.confidence.toFixed(3)}`,
                                    `Lift: ${rule.lift.toFixed(3)}`
                                ];
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: 'Support'
                        },
                        min: 0
                    },
                    y: {
                        title: {
                            display: true,
                            text: 'Confidence'
                        },
                        min: 0,
                        max: 1
                    }
                }
            }
        });
    }

    showClusteringResults() {
        document.getElementById('results-section').classList.remove('hidden');
        this.switchResultsTab('clustering-results');

        const results = this.analysisResults.clustering;
        
        if (results.error) {
            document.getElementById('clustering-chart').innerHTML = 
                `<div class="error-message">${results.error}</div>`;
            document.getElementById('cluster-info').innerHTML = '';
            return;
        }

        this.renderClusteringChart(results);
        this.showClusterInfo(results);
    }

    renderClusteringChart(results) {
        const ctx = document.getElementById('clustering-chart').getContext('2d');
        
        if (this.currentClusterChart) {
            this.currentClusterChart.destroy();
        }

        const coordinates = results.coordinates;
        const clusters = results.clusters;
        const uniqueClusters = [...new Set(clusters)].sort((a, b) => a - b);

        const clusterColors = [
            '#667eea', '#764ba2', '#f093fb', '#4facfe', '#00f2fe',
            '#43e97b', '#38f9d7', '#fa709a', '#fee140', '#ff6b6b'
        ];

        const datasets = uniqueClusters.map(clusterId => {
            const clusterPoints = coordinates.filter((_, index) => clusters[index] === clusterId);
            return {
                label: `Cluster ${clusterId}`,
                data: clusterPoints.map(point => ({x: point[0], y: point[1]})),
                backgroundColor: clusterColors[clusterId % clusterColors.length],
                borderColor: clusterColors[clusterId % clusterColors.length],
                pointRadius: 8,
                pointHoverRadius: 10
            };
        });

        this.currentClusterChart = new Chart(ctx, {
            type: 'scatter',
            data: {
                datasets: datasets
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: {
                        display: true,
                        text: `Product Clusters (${results.optimal_k} clusters found)`
                    },
                    tooltip: {
                        callbacks: {
                            label: (context) => {
                                return `Cluster ${uniqueClusters[context.datasetIndex]}`;
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: `Principal Component 1 (${(results.explained_variance[0] * 100).toFixed(1)}%)`
                        }
                    },
                    y: {
                        title: {
                            display: true,
                            text: `Principal Component 2 (${(results.explained_variance[1] * 100).toFixed(1)}%)`
                        }
                    }
                }
            }
        });
    }

    showClusterInfo(results) {
        const clusterInfoDiv = document.getElementById('cluster-info');
        
        if (results.cluster_characteristics) {
            clusterInfoDiv.innerHTML = Object.keys(results.cluster_characteristics).map(clusterId => {
                const characteristics = results.cluster_characteristics[clusterId];
                return `
                    <div class="cluster-card">
                        <h3>Cluster ${clusterId} Characteristics</h3>
                        <div class="cluster-stats">
                            ${Object.keys(characteristics).map(feature => `
                                <div class="cluster-stat">
                                    <strong>${feature}:</strong> 
                                    <span>${characteristics[feature].toFixed(2)}</span>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                `;
            }).join('');
        } else {
            clusterInfoDiv.innerHTML = '<p>No cluster characteristics available.</p>';
        }
    }

    showMessage(message, type = 'info') {
        // Remove existing messages
        const existingMessages = document.querySelectorAll('.message');
        existingMessages.forEach(msg => msg.remove());
        
        // Create new message
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${type === 'error' ? 'error-message' : 'success-message'}`;
        messageDiv.textContent = message;
        messageDiv.style.margin = '10px 0';
        
        // Insert after the header
        const header = document.querySelector('header');
        header.parentNode.insertBefore(messageDiv, header.nextSibling);
        
        // Auto remove after 5 seconds
        setTimeout(() => {
            if (messageDiv.parentNode) {
                messageDiv.parentNode.removeChild(messageDiv);
            }
        }, 5000);
    }

    showLoading(message) {
        const overlay = document.getElementById('loading-overlay');
        const messageElement = document.getElementById('loading-message');
        messageElement.textContent = message;
        overlay.classList.remove('hidden');
    }

    hideLoading() {
        const overlay = document.getElementById('loading-overlay');
        overlay.classList.add('hidden');
    }
}

// Initialize the application when the page loads
document.addEventListener('DOMContentLoaded', () => {
    console.log('🚀 Sales Analytics Platform Initialized');
    new SalesAnalyticsApp();
});

// Test server connection on load
window.addEventListener('load', async () => {
    try {
        const response = await fetch('/test');
        const data = await response.json();
        console.log('✅ Server connection test:', data);
    } catch (error) {
        console.error('❌ Server connection failed:', error);
    }
});