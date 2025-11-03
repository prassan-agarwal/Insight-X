from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import pandas as pd
import numpy as np
import json
import os
import traceback
from datetime import datetime, timedelta
import joblib
import requests
import re

# ML Libraries
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.linear_model import LinearRegression
from mlxtend.frequent_patterns import apriori, association_rules
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__)
CORS(app)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create directories if they don't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('models', exist_ok=True)

class DataAnalyzer:
    def __init__(self):
        self.df = None
        self.analysis_results = {}
    
    def analyze_data_structure(self, df):
        """Automatically analyze CSV structure and suggest analysis options"""
        try:
            analysis = {
                'columns': [],
                'suggestions': {},
                'data_quality': {}
            }
            
            for col in df.columns:
                # Clean the column name
                clean_col = str(col).strip()
                
                col_info = {
                    'name': clean_col,
                    'type': str(df[col].dtype),
                    'unique_values': int(df[col].nunique()),
                    'missing_values': int(df[col].isnull().sum()),
                    'sample_data': df[col].dropna().head(3).astype(str).tolist()
                }
                
                # Detect column type more specifically
                if pd.api.types.is_numeric_dtype(df[col]):
                    col_info['detected_type'] = 'numeric'
                    try:
                        col_info['stats'] = {
                            'mean': float(df[col].mean()) if len(df[col].dropna()) > 0 else 0,
                            'std': float(df[col].std()) if len(df[col].dropna()) > 0 else 0,
                            'min': float(df[col].min()) if len(df[col].dropna()) > 0 else 0,
                            'max': float(df[col].max()) if len(df[col].dropna()) > 0 else 0
                        }
                    except:
                        col_info['stats'] = {'mean': 0, 'std': 0, 'min': 0, 'max': 0}
                elif pd.api.types.is_datetime64_any_dtype(df[col]):
                    col_info['detected_type'] = 'datetime'
                else:
                    # Try to convert to datetime
                    try:
                        pd.to_datetime(df[col])
                        col_info['detected_type'] = 'datetime'
                    except:
                        col_info['detected_type'] = 'categorical'
                
                analysis['columns'].append(col_info)
            
            # Suggest analysis options
            numeric_cols = [col for col in analysis['columns'] if col['detected_type'] == 'numeric']
            categorical_cols = [col for col in analysis['columns'] if col['detected_type'] == 'categorical']
            datetime_cols = [col for col in analysis['columns'] if col['detected_type'] == 'datetime']
            
            # Prediction suggestions
            prediction_targets = [col['name'] for col in numeric_cols]
            recommended_target = prediction_targets[0] if prediction_targets else None
            
            analysis['suggestions'] = {
                'prediction': {
                    'possible_targets': prediction_targets,
                    'recommended_target': recommended_target,
                    'features': [col['name'] for col in numeric_cols + categorical_cols if col['name'] != recommended_target]
                },
                'association': {
                    'transaction_id_candidates': [col['name'] for col in categorical_cols if 1 < col['unique_values'] < len(df) * 0.8],
                    'product_candidates': [col['name'] for col in categorical_cols if 1 < col['unique_values'] < 100]
                },
                'clustering': {
                    'feature_candidates': [col['name'] for col in numeric_cols]
                }
            }
            
            return analysis
        except Exception as e:
            raise Exception(f"Error in data analysis: {str(e)}")

class SalesPredictor:
    def predict_sales(self, df, target_column, date_column=None):
        """Simple sales prediction using multiple approaches"""
        try:
            results = {}
            
            if date_column and date_column in df.columns:
                # Time series prediction
                try:
                    df = df.sort_values(date_column)
                    df['time_index'] = range(len(df))
                    
                    # Simple linear regression for trend
                    X = df[['time_index']].values
                    y = df[target_column].values
                    
                    model = LinearRegression()
                    model.fit(X, y)
                    
                    # Predict next 30 periods
                    future_indices = np.array(range(len(df), len(df) + 30)).reshape(-1, 1)
                    future_predictions = model.predict(future_indices)
                    
                    results['time_series'] = {
                        'historical': df[target_column].tolist(),
                        'dates': df[date_column].astype(str).tolist(),
                        'predictions': future_predictions.tolist(),
                        'future_dates': self.generate_future_dates(df, date_column, 30)
                    }
                except Exception as e:
                    print(f"Time series prediction failed: {e}")
                    # Fallback to simple statistics
                    pass
            
            # Overall statistics and trends
            if len(df) > 1:
                trend = 'increasing' if df[target_column].iloc[-1] > df[target_column].iloc[0] else 'decreasing'
                growth_rate = float((df[target_column].iloc[-1] - df[target_column].iloc[0]) / df[target_column].iloc[0] * 100) if df[target_column].iloc[0] != 0 else 0
            else:
                trend = 'stable'
                growth_rate = 0
            
            results['statistics'] = {
                'current_mean': float(df[target_column].mean()),
                'current_std': float(df[target_column].std()),
                'trend': trend,
                'growth_rate': growth_rate
            }
            
            return results
        except Exception as e:
            return {'error': str(e)}
    
    def generate_future_dates(self, df, date_column, periods):
        """Generate future dates for prediction"""
        try:
            dates = pd.to_datetime(df[date_column])
            last_date = dates.iloc[-1]
            
            if pd.api.types.is_datetime64_any_dtype(dates):
                date_range = pd.date_range(start=last_date + timedelta(days=1), periods=periods)
                return date_range.strftime('%Y-%m-%d').tolist()
            else:
                return [f'Period {i}' for i in range(1, periods + 1)]
        except:
            return [f'Period {i}' for i in range(1, periods + 1)]

class AssociationFinder:
    def find_associations(self, df, transaction_col, product_col):
        """Find product associations using market basket analysis"""
        try:
            # Check if columns exist
            if transaction_col not in df.columns or product_col not in df.columns:
                return {'error': 'Selected columns not found in data'}
            
            # Create transaction dataset
            transactions = df.groupby(transaction_col)[product_col].apply(list).reset_index()
            
            if len(transactions) == 0:
                return []
            
            # Get all unique products
            all_products = df[product_col].unique()
            if len(all_products) == 0:
                return []
            
            # Create binary matrix
            binary_matrix = []
            for _, row in transactions.iterrows():
                transaction_products = row[product_col]
                if not isinstance(transaction_products, list):
                    transaction_products = [transaction_products]
                binary_row = [1 if product in transaction_products else 0 for product in all_products]
                binary_matrix.append(binary_row)
            
            binary_df = pd.DataFrame(binary_matrix, columns=all_products)
            
            # Find frequent itemsets with lower support for small datasets
            min_support = max(0.01, 2.0 / len(transactions))
            
            try:
                frequent_itemsets = apriori(binary_df, min_support=min_support, use_colnames=True, low_memory=True)
                
                if len(frequent_itemsets) > 0:
                    rules = association_rules(frequent_itemsets, metric="confidence", min_threshold=0.1)
                    
                    # Format results
                    associations = []
                    for _, rule in rules.head(20).iterrows():
                        associations.append({
                            'antecedents': list(rule['antecedents']),
                            'consequents': list(rule['consequents']),
                            'support': float(rule['support']),
                            'confidence': float(rule['confidence']),
                            'lift': float(rule['lift'])
                        })
                    
                    return associations
                else:
                    return []
            except Exception as e:
                return {'error': f'Association mining failed: {str(e)}'}
                
        except Exception as e:
            return {'error': str(e)}

class ProductClusterer:
    def cluster_products(self, df, feature_columns):
        """Cluster products based on selected features"""
        try:
            # Check if features exist
            missing_features = [f for f in feature_columns if f not in df.columns]
            if missing_features:
                return {'error': f'Features not found: {missing_features}'}
            
            # Prepare data
            X = df[feature_columns].fillna(0)
            
            # Remove constant columns
            X = X.loc[:, X.std() > 0]
            
            if len(X.columns) < 2:
                return {'error': 'Need at least 2 varying features for clustering'}
            
            # Standardize features
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            # Find optimal number of clusters
            optimal_k = self.find_optimal_clusters(X_scaled)
            
            # Perform clustering
            kmeans = KMeans(n_clusters=optimal_k, random_state=42, n_init=10)
            clusters = kmeans.fit_predict(X_scaled)
            
            # Reduce dimensions for visualization
            pca = PCA(n_components=2)
            X_pca = pca.fit_transform(X_scaled)
            
            # Prepare results
            results = {
                'clusters': clusters.tolist(),
                'coordinates': X_pca.tolist(),
                'cluster_centers': kmeans.cluster_centers_.tolist(),
                'optimal_k': optimal_k,
                'explained_variance': pca.explained_variance_ratio_.tolist(),
                'features_used': X.columns.tolist()
            }
            
            # Add cluster characteristics
            df_result = df.copy()
            df_result['cluster'] = clusters
            cluster_stats = df_result.groupby('cluster')[feature_columns].mean().to_dict()
            results['cluster_characteristics'] = cluster_stats
            
            return results
        except Exception as e:
            return {'error': str(e)}
    
    def find_optimal_clusters(self, X, max_k=10):
        """Find optimal number of clusters using silhouette score"""
        if len(X) <= 2:
            return 1
        
        best_k = 2
        best_score = -1
        
        for k in range(2, min(max_k, len(X) - 1)):
            try:
                kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
                labels = kmeans.fit_predict(X)
                score = silhouette_score(X, labels)
                
                if score > best_score:
                    best_score = score
                    best_k = k
            except:
                continue
        
        return best_k

class AIAssistant:
    def __init__(self):
        self.ollama_url = "http://localhost:11434/api/generate"
        self.model_name = "mistral"
    
    def generate_response(self, user_message, data_context=None, analysis_results=None):
        """Generate AI response using local Ollama"""
        try:
            # First, try to extract numeric data from the actual dataset
            numeric_response = self.extract_numeric_data(user_message)
            if numeric_response:
                return numeric_response
            
            # If no numeric data found, use AI
            prompt = self.build_prompt(user_message, data_context, analysis_results)
            
            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "stream": False
            }
            
            print(f"🤖 Sending request to local Ollama at {self.ollama_url}")
            
            response = requests.post(self.ollama_url, json=payload, timeout=120)
            
            if response.status_code == 200:
                result = response.json()
                response_text = result.get('response', 'I apologize, but I could not generate a response at this time.')
                print(f"✅ AI Response received: {len(response_text)} characters")
                return response_text
            else:
                return f"I'm sorry, but the AI service returned an error (Status: {response.status_code})."
                
        except requests.exceptions.ConnectionError:
            return "I cannot connect to the local Ollama service. Please make sure Ollama is running on your computer. Open terminal and run: 'ollama serve'"
        except requests.exceptions.Timeout:
            return "The AI service is taking too long to respond. Please try again in a moment."
        except Exception as e:
            return f"An error occurred while processing your request: {str(e)}"
    
    def extract_numeric_data(self, user_message):
        """Extract actual numeric data from the dataset based on user query"""
        try:
            if analyzer.df is None:
                return None
            
            df = analyzer.df
            user_message_lower = user_message.lower()
            
            # Monthly sales analysis for 2023
            if any(word in user_message_lower for word in ['month', 'monthly', 'january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december']):
                return self.get_monthly_sales_data(df, user_message_lower)
            
            # Total sales queries
            if any(word in user_message_lower for word in ['total sales', 'total revenue', 'sum of sales', 'overall sales']):
                return self.get_total_sales(df)
            
            # Average sales
            if any(word in user_message_lower for word in ['average sales', 'mean sales', 'avg sales']):
                return self.get_average_sales(df)
            
            # Top products
            if any(word in user_message_lower for word in ['top product', 'best product', 'highest selling', 'most sold']):
                return self.get_top_products(df)
            
            # Yearly analysis
            if any(word in user_message_lower for word in ['2023', 'yearly', 'annual']):
                return self.get_yearly_summary(df)
            
            # Basic statistics
            if any(word in user_message_lower for word in ['statistics', 'stats', 'summary of data', 'data overview']):
                return self.get_basic_statistics(df)
                
            return None
            
        except Exception as e:
            print(f"Error extracting numeric data: {e}")
            return None
    
    def get_monthly_sales_data(self, df, user_message):
        """Get actual monthly sales data from the dataset"""
        try:
            # Find sales column
            sales_columns = [col for col in df.columns if any(word in col.lower() for word in ['sales', 'revenue', 'amount', 'price', 'total'])]
            date_columns = [col for col in df.columns if any(word in col.lower() for word in ['date', 'month', 'year', 'time'])]
            
            if not sales_columns or not date_columns:
                return "I cannot find sales and date columns in your data to calculate monthly sales."
            
            sales_col = sales_columns[0]
            date_col = date_columns[0]
            
            # Convert date column to datetime and extract month
            try:
                df['month'] = pd.to_datetime(df[date_col]).dt.month
                df['year'] = pd.to_datetime(df[date_col]).dt.year
            except:
                return "I cannot process the date column. Please make sure it contains valid dates."
            
            # Filter for 2023 if year column exists
            if 'year' in df.columns:
                df_2023 = df[df['year'] == 2023]
                if len(df_2023) == 0:
                    df_2023 = df  # Use all data if no 2023 data found
            else:
                df_2023 = df
            
            # Calculate monthly totals
            monthly_sales = df_2023.groupby('month')[sales_col].sum()
            
            month_names = {
                1: 'January', 2: 'February', 3: 'March', 4: 'April', 5: 'May', 6: 'June',
                7: 'July', 8: 'August', 9: 'September', 10: 'October', 11: 'November', 12: 'December'
            }
            
            response = "📊 **Monthly Sales Data:**\n\n"
            total_sales = 0
            monthly_data = []
            
            for month_num in range(1, 13):
                sales_amount = monthly_sales.get(month_num, 0)
                total_sales += sales_amount
                month_name = month_names[month_num]
                monthly_data.append((month_name, sales_amount))
                response += f"• {month_name}: ${sales_amount:,.2f}\n"
            
            response += f"\n**Total Sales:** ${total_sales:,.2f}\n"
            response += f"**Average Monthly Sales:** ${total_sales/12:,.2f}\n"
            
            # Find best and worst months
            if not monthly_sales.empty:
                best_month_num = monthly_sales.idxmax()
                worst_month_num = monthly_sales.idxmin()
                response += f"**Best Month:** {month_names[best_month_num]} (${monthly_sales[best_month_num]:,.2f})\n"
                response += f"**Worst Month:** {month_names[worst_month_num]} (${monthly_sales[worst_month_num]:,.2f})"
            
            return response
            
        except Exception as e:
            print(f"Error in monthly sales calculation: {e}")
            return None
    
    def get_total_sales(self, df):
        """Get total sales from dataset"""
        try:
            sales_columns = [col for col in df.columns if any(word in col.lower() for word in ['sales', 'revenue', 'amount', 'price', 'total'])]
            if not sales_columns:
                return None
            
            sales_col = sales_columns[0]
            total_sales = df[sales_col].sum()
            
            return f"💰 **Total Sales:** ${total_sales:,.2f}\n\nBased on {len(df)} transactions in your dataset."
            
        except Exception as e:
            print(f"Error calculating total sales: {e}")
            return None
    
    def get_average_sales(self, df):
        """Get average sales from dataset"""
        try:
            sales_columns = [col for col in df.columns if any(word in col.lower() for word in ['sales', 'revenue', 'amount', 'price', 'total'])]
            if not sales_columns:
                return None
            
            sales_col = sales_columns[0]
            avg_sales = df[sales_col].mean()
            median_sales = df[sales_col].median()
            max_sales = df[sales_col].max()
            min_sales = df[sales_col].min()
            
            return f"📈 **Sales Statistics:**\n• Average Sale: ${avg_sales:,.2f}\n• Median Sale: ${median_sales:,.2f}\n• Highest Sale: ${max_sales:,.2f}\n• Lowest Sale: ${min_sales:,.2f}\n• Total Transactions: {len(df):,}"
            
        except Exception as e:
            print(f"Error calculating average sales: {e}")
            return None
    
    def get_top_products(self, df):
        """Get top products from dataset"""
        try:
            product_columns = [col for col in df.columns if any(word in col.lower() for word in ['product', 'item', 'sku', 'description'])]
            sales_columns = [col for col in df.columns if any(word in col.lower() for word in ['sales', 'revenue', 'amount', 'price', 'total'])]
            
            if not product_columns or not sales_columns:
                return None
            
            product_col = product_columns[0]
            sales_col = sales_columns[0]
            
            # Group by product and sum sales
            product_sales = df.groupby(product_col)[sales_col].sum().sort_values(ascending=False)
            
            response = "🏆 **Top Products by Sales:**\n\n"
            for i, (product, sales) in enumerate(product_sales.head(5).items(), 1):
                response += f"{i}. {product}: ${sales:,.2f}\n"
            
            total_sales = product_sales.sum()
            response += f"\n**Total Revenue from Top 5:** ${product_sales.head(5).sum():,.2f}"
            response += f"\n**Percentage of Total:** {(product_sales.head(5).sum()/total_sales*100):.1f}%"
            
            return response
            
        except Exception as e:
            print(f"Error finding top products: {e}")
            return None
    
    def get_yearly_summary(self, df):
        """Get yearly summary from dataset"""
        try:
            sales_columns = [col for col in df.columns if any(word in col.lower() for word in ['sales', 'revenue', 'amount', 'price', 'total'])]
            date_columns = [col for col in df.columns if any(word in col.lower() for word in ['date', 'month', 'year', 'time'])]
            
            if not sales_columns:
                return None
            
            sales_col = sales_columns[0]
            total_sales = df[sales_col].sum()
            avg_sales = df[sales_col].mean()
            
            response = f"📅 **2023 Sales Summary:**\n\n"
            response += f"• Total Sales: ${total_sales:,.2f}\n"
            response += f"• Average Transaction: ${avg_sales:,.2f}\n"
            response += f"• Total Transactions: {len(df):,}\n"
            
            if date_columns:
                try:
                    date_col = date_columns[0]
                    df['month'] = pd.to_datetime(df[date_col]).dt.month
                    monthly_sales = df.groupby('month')[sales_col].sum()
                    if not monthly_sales.empty:
                        best_month = monthly_sales.idxmax()
                        month_names = {1: 'January', 2: 'February', 3: 'March', 4: 'April', 5: 'May', 6: 'June',
                                     7: 'July', 8: 'August', 9: 'September', 10: 'October', 11: 'November', 12: 'December'}
                        response += f"• Best Month: {month_names.get(best_month, 'Unknown')}\n"
                except:
                    pass
            
            return response
            
        except Exception as e:
            print(f"Error in yearly summary: {e}")
            return None
    
    def get_basic_statistics(self, df):
        """Get basic statistics about the dataset"""
        try:
            response = "📋 **Dataset Overview:**\n\n"
            response += f"• Total Rows: {len(df):,}\n"
            response += f"• Total Columns: {len(df.columns):,}\n"
            response += f"• Data Size: {df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB\n\n"
            
            response += "**Column Summary:**\n"
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            categorical_cols = df.select_dtypes(include=['object']).columns
            
            if len(numeric_cols) > 0:
                response += f"• Numeric Columns: {len(numeric_cols)}\n"
                for col in numeric_cols[:3]:  # Show first 3 numeric columns
                    response += f"  - {col}: Mean ${df[col].mean():,.2f}, Max ${df[col].max():,.2f}\n"
            
            if len(categorical_cols) > 0:
                response += f"• Categorical Columns: {len(categorical_cols)}\n"
                for col in categorical_cols[:3]:  # Show first 3 categorical columns
                    response += f"  - {col}: {df[col].nunique()} unique values\n"
            
            return response
            
        except Exception as e:
            print(f"Error getting basic statistics: {e}")
            return None
    
    def build_prompt(self, user_message, data_context, analysis_results):
        """Build a context-aware prompt for the AI"""
        
        base_prompt = """You are a helpful AI data analyst assistant. Your role is to help users understand their data, provide insights, and guide them through data analysis processes. Be concise, helpful, and focus on practical advice.

User Question: {user_question}

""".format(user_question=user_message)

        # Add data context if available
        if data_context:
            base_prompt += f"""
Current Data Context:
- File: {data_context.get('filename', 'No file loaded')}
- Size: {data_context.get('row_count', 0)} rows, {data_context.get('column_count', 0)} columns
"""
            
            if data_context.get('analysis'):
                analysis = data_context['analysis']
                base_prompt += "- Columns:\n"
                for col in analysis.get('columns', [])[:10]:  # Show first 10 columns
                    base_prompt += f"  * {col['name']} ({col['detected_type']}) - {col['unique_values']} unique values\n"

        base_prompt += """
Please provide a helpful response that addresses the user's question while considering the available data context. If the user hasn't uploaded data yet, guide them to do so. If they're asking about specific analyses, provide practical advice based on their data.

Response: """

        return base_prompt

# Global instances
analyzer = DataAnalyzer()
predictor = SalesPredictor()
associator = AssociationFinder()
clusterer = ProductClusterer()
ai_assistant = AIAssistant()

@app.route('/')
def serve_frontend():
    return send_from_directory('static', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('static', path)

@app.route('/test')
def test():
    return jsonify({'status': 'OK', 'message': 'Flask server is working!'})

@app.route('/upload', methods=['POST'])
def upload_file():
    try:
        print("=== UPLOAD ENDPOINT HIT ===")
        
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        print(f"File received: {file.filename}")
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not file.filename.lower().endswith('.csv'):
            return jsonify({'error': 'Please upload a CSV file'}), 400
        
        # Create filename with timestamp
        filename = datetime.now().strftime("%Y%m%d_%H%M%S_") + file.filename
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        print(f"Saving to: {filepath}")
        
        # Save file
        file.save(filepath)
        
        # Read CSV with error handling
        try:
            # Try different encodings
            try:
                df = pd.read_csv(filepath)
            except UnicodeDecodeError:
                df = pd.read_csv(filepath, encoding='latin-1')
            except Exception as e:
                return jsonify({'error': f'Error reading CSV: {str(e)}'}), 400
            
            print(f"CSV read successfully: {len(df)} rows, {len(df.columns)} columns")
            print(f"Columns: {df.columns.tolist()}")
            
        except Exception as e:
            return jsonify({'error': f'Error reading CSV file: {str(e)}'}), 400
        
        # Analyze data structure
        try:
            analysis = analyzer.analyze_data_structure(df)
            print("Data analysis completed successfully")
        except Exception as e:
            return jsonify({'error': f'Error analyzing data: {str(e)}'}), 400
        
        # Store dataframe
        analyzer.df = df
        
        return jsonify({
            'success': True,
            'filename': filename,
            'row_count': len(df),
            'column_count': len(df.columns),
            'analysis': analysis
        })
            
    except Exception as e:
        print(f"ERROR in upload: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/analyze/prediction', methods=['POST'])
def analyze_prediction():
    try:
        data = request.json
        target_column = data.get('target_column')
        date_column = data.get('date_column')
        
        if analyzer.df is None:
            return jsonify({'error': 'No data loaded. Please upload a file first.'}), 400
        
        if not target_column:
            return jsonify({'error': 'Target column is required'}), 400
        
        if target_column not in analyzer.df.columns:
            return jsonify({'error': f'Target column "{target_column}" not found in data'}), 400
        
        results = predictor.predict_sales(analyzer.df, target_column, date_column)
        return jsonify(results)
        
    except Exception as e:
        print(f"Prediction error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/analyze/association', methods=['POST'])
def analyze_association():
    try:
        data = request.json
        transaction_col = data.get('transaction_column')
        product_col = data.get('product_column')
        
        if analyzer.df is None:
            return jsonify({'error': 'No data loaded. Please upload a file first.'}), 400
        
        if not transaction_col or not product_col:
            return jsonify({'error': 'Both transaction and product columns are required'}), 400
        
        results = associator.find_associations(analyzer.df, transaction_col, product_col)
        return jsonify(results)
        
    except Exception as e:
        print(f"Association error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/analyze/clustering', methods=['POST'])
def analyze_clustering():
    try:
        data = request.json
        feature_columns = data.get('feature_columns', [])
        
        if analyzer.df is None:
            return jsonify({'error': 'No data loaded. Please upload a file first.'}), 400
        
        if len(feature_columns) < 2:
            return jsonify({'error': 'Select at least 2 features for clustering'}), 400
        
        results = clusterer.cluster_products(analyzer.df, feature_columns)
        return jsonify(results)
        
    except Exception as e:
        print(f"Clustering error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/ai/chat', methods=['POST'])
def ai_chat():
    """Endpoint for AI assistant chat"""
    try:
        data = request.json
        user_message = data.get('message', '')
        current_data = data.get('current_data')
        analysis_results = data.get('analysis_results', {})
        
        if not user_message:
            return jsonify({'success': False, 'error': 'No message provided'}), 400
        
        print(f"🤖 AI Chat request received: {user_message}")
        print(f"📊 Data context: {'Available' if current_data else 'No data'}")
        
        # Generate AI response
        ai_response = ai_assistant.generate_response(user_message, current_data, analysis_results)
        
        return jsonify({
            'success': True,
            'response': ai_response
        })
        
    except Exception as e:
        print(f"AI Chat error: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/test-ollama', methods=['GET'])
def test_ollama():
    """Test endpoint to check if Ollama is working"""
    try:
        print("🧪 Testing Ollama connection...")
        response = requests.get("http://localhost:11434/api/tags", timeout=10)
        if response.status_code == 200:
            models = response.json().get('models', [])
            model_names = [model.get('name', 'Unknown') for model in models]
            return jsonify({
                'success': True,
                'message': 'Ollama is running correctly!',
                'available_models': model_names
            })
        else:
            return jsonify({
                'success': False,
                'message': f'Ollama responded with error: {response.status_code}'
            })
    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'message': 'Cannot connect to Ollama. Make sure it is running on localhost:11434'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error testing Ollama: {str(e)}'
        })

if __name__ == '__main__':
    print("🚀 Starting Sales Analytics Platform...")
    print("📊 Server will be available at: http://127.0.0.1:5000")
    print("💡 Make sure to upload a CSV file with appropriate columns")
    print("🤖 AI Assistant feature enabled")
    print("🔮 Using LOCAL Ollama Mistral model")
    print("🔌 Make sure Ollama is running: 'ollama serve'")
    print("🧪 Test Ollama connection: http://127.0.0.1:5000/test-ollama")
    app.run(debug=True, port=5000)