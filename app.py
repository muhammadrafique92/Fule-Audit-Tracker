import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import folium
from streamlit_folium import folium_static
from geopy.distance import geodesic
import warnings
warnings.filterwarnings('ignore')

# Configure Streamlit page
st.set_page_config(
    page_title="Fuel Pilferage Tracker",
    page_icon="⛽",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #2E86C1;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-container {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .alert-high {
        background-color: #ffebee;
        border-left: 5px solid #f44336;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    .alert-medium {
        background-color: #fff3e0;
        border-left: 5px solid #ff9800;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    .alert-low {
        background-color: #e8f5e8;
        border-left: 5px solid #4caf50;
        padding: 1rem;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)

class FuelPilferageTracker:
    def __init__(self):
        self.vehicle_data = None
        self.fuel_records = None
        self.site_coordinates = None
        self.processed_data = None
        
    def load_data(self, vehicle_file, fuel_file, coordinates_file):
        """Load and validate uploaded Excel files"""
        try:
            # Load vehicle tracking report
            self.vehicle_data = pd.read_excel(vehicle_file)
            
            # Load fuel poured records
            self.fuel_records = pd.read_excel(fuel_file)
            
            # Load site coordinates
            self.site_coordinates = pd.read_excel(coordinates_file)
            
            return True, "Data loaded successfully!"
        except Exception as e:
            return False, f"Error loading data: {str(e)}"
    
    def preprocess_data(self):
        """Clean and preprocess the data"""
        try:
            # Standardize column names (remove spaces, convert to lowercase)
            if self.vehicle_data is not None:
                self.vehicle_data.columns = self.vehicle_data.columns.str.strip().str.lower().str.replace(' ', '_')
                st.write("Vehicle data columns:", list(self.vehicle_data.columns))
            
            if self.fuel_records is not None:
                self.fuel_records.columns = self.fuel_records.columns.str.strip().str.lower().str.replace(' ', '_')
                st.write("Fuel records columns:", list(self.fuel_records.columns))
            
            if self.site_coordinates is not None:
                self.site_coordinates.columns = self.site_coordinates.columns.str.strip().str.lower().str.replace(' ', '_')
                st.write("Site coordinates columns:", list(self.site_coordinates.columns))
            
            # Convert date columns to datetime more robustly
            date_keywords = ['date', 'time', 'timestamp']
            
            # Process vehicle data
            if self.vehicle_data is not None:
                for col in self.vehicle_data.columns:
                    if any(keyword in col for keyword in date_keywords):
                        self.vehicle_data[col] = pd.to_datetime(self.vehicle_data[col], errors='coerce')
                        st.write(f"Converted vehicle column '{col}' to datetime")
            
            # Process fuel records
            if self.fuel_records is not None:
                for col in self.fuel_records.columns:
                    if any(keyword in col for keyword in date_keywords):
                        self.fuel_records[col] = pd.to_datetime(self.fuel_records[col], errors='coerce')
                        st.write(f"Converted fuel column '{col}' to datetime")
            
            return True, "Data preprocessing completed!"
        except Exception as e:
            return False, f"Error in preprocessing: {str(e)}"
    
    def calculate_distance(self, lat1, lon1, lat2, lon2):
        """Calculate distance between two coordinates"""
        try:
            return geodesic((lat1, lon1), (lat2, lon2)).meters  # Return in meters
        except:
            return None
    
    def find_site_visits(self, proximity_radius=100):
        """Find vehicle visits to sites based on GPS proximity - Optimized version"""
        if self.vehicle_data is None or self.site_coordinates is None:
            return None
        
        try:
            # Find GPS coordinate columns in vehicle data
            vehicle_lat_col = None
            vehicle_lon_col = None
            vehicle_date_col = None
            vehicle_id_col = None
            
            for col in self.vehicle_data.columns:
                col_lower = col.lower()
                if 'lat' in col_lower and vehicle_lat_col is None:
                    vehicle_lat_col = col
                elif 'lon' in col_lower and vehicle_lon_col is None:
                    vehicle_lon_col = col
                elif pd.api.types.is_datetime64_any_dtype(self.vehicle_data[col]):
                    vehicle_date_col = col
                elif 'vehicle' in col_lower and 'id' in col_lower:
                    vehicle_id_col = col
            
            # Find coordinate columns in site data
            site_lat_col = None
            site_lon_col = None
            site_id_col = None
            
            for col in self.site_coordinates.columns:
                col_lower = col.lower()
                if 'lat' in col_lower and site_lat_col is None:
                    site_lat_col = col
                elif 'lon' in col_lower and site_lon_col is None:
                    site_lon_col = col
                elif 'site' in col_lower and 'id' in col_lower:
                    site_id_col = col
            
            if not all([vehicle_lat_col, vehicle_lon_col, site_lat_col, site_lon_col]):
                st.error(f"GPS columns not found. Vehicle: {vehicle_lat_col}, {vehicle_lon_col} | Site: {site_lat_col}, {site_lon_col}")
                return None
            
            st.info(f"Using GPS columns - Vehicle: {vehicle_lat_col}, {vehicle_lon_col} | Site: {site_lat_col}, {site_lon_col}")
            
            # Filter out invalid coordinates first
            valid_vehicle_data = self.vehicle_data[
                (self.vehicle_data[vehicle_lat_col].notna()) &
                (self.vehicle_data[vehicle_lon_col].notna()) &
                (self.vehicle_data[vehicle_lat_col] != 0) &
                (self.vehicle_data[vehicle_lon_col] != 0)
            ].copy()
            
            valid_site_data = self.site_coordinates[
                (self.site_coordinates[site_lat_col].notna()) &
                (self.site_coordinates[site_lon_col].notna()) &
                (self.site_coordinates[site_lat_col] != 0) &
                (self.site_coordinates[site_lon_col] != 0)
            ].copy()
            
            if valid_vehicle_data.empty or valid_site_data.empty:
                st.error("No valid GPS coordinates found in the data")
                return None
            
            st.info(f"Processing {len(valid_vehicle_data)} vehicle points and {len(valid_site_data)} sites...")
            
            # Convert to numpy arrays for faster calculation
            vehicle_coords = valid_vehicle_data[[vehicle_lat_col, vehicle_lon_col]].values
            site_coords = valid_site_data[[site_lat_col, site_lon_col]].values
            
            # Use vectorized distance calculation with approximate method for speed
            site_visits = []
            proximity_km = proximity_radius / 1000  # Convert to km for faster rough calculation
            
            # Process in batches to show progress
            batch_size = 100
            total_batches = len(valid_vehicle_data) // batch_size + 1
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            for batch_idx in range(0, len(valid_vehicle_data), batch_size):
                batch_end = min(batch_idx + batch_size, len(valid_vehicle_data))
                batch_vehicle_data = valid_vehicle_data.iloc[batch_idx:batch_end]
                batch_coords = vehicle_coords[batch_idx:batch_end]
                
                # Quick distance approximation using Euclidean distance
                for v_idx, (_, vehicle_record) in enumerate(batch_vehicle_data.iterrows()):
                    v_lat = batch_coords[v_idx, 0]
                    v_lon = batch_coords[v_idx, 1]
                    v_date = vehicle_record.get(vehicle_date_col) if vehicle_date_col else None
                    v_id = vehicle_record.get(vehicle_id_col, 'Unknown') if vehicle_id_col else 'Unknown'
                    
                    # Calculate distances to all sites using broadcasting
                    lat_diff = site_coords[:, 0] - v_lat
                    lon_diff = site_coords[:, 1] - v_lon
                    
                    # Approximate distance in degrees (faster than haversine)
                    approx_dist = np.sqrt(lat_diff**2 + (lon_diff * np.cos(np.radians(v_lat)))**2)
                    
                    # Convert to rough meters (1 degree ≈ 111km)
                    approx_dist_m = approx_dist * 111000
                    
                    # Find sites within radius
                    nearby_sites = np.where(approx_dist_m <= proximity_radius)[0]
                    
                    for site_idx in nearby_sites:
                        site_record = valid_site_data.iloc[site_idx]
                        s_lat = site_record[site_lat_col]
                        s_lon = site_record[site_lon_col]
                        s_id = site_record.get(site_id_col, f'Site_{site_idx}') if site_id_col else f'Site_{site_idx}'
                        
                        # Calculate precise distance only for nearby sites
                        precise_distance = self.calculate_distance(v_lat, v_lon, s_lat, s_lon)
                        
                        if precise_distance and precise_distance <= proximity_radius:
                            site_visits.append({
                                'vehicle_id': v_id,
                                'site_id': s_id,
                                'visit_date': v_date,
                                'distance_meters': precise_distance,
                                'vehicle_lat': v_lat,
                                'vehicle_lon': v_lon,
                                'site_lat': s_lat,
                                'site_lon': s_lon
                            })
                
                # Update progress
                progress = (batch_idx + batch_size) / len(valid_vehicle_data)
                progress_bar.progress(min(progress, 1.0))
                status_text.text(f"Processed {min(batch_end, len(valid_vehicle_data))}/{len(valid_vehicle_data)} vehicle records...")
            
            progress_bar.empty()
            status_text.empty()
            
            return pd.DataFrame(site_visits)
            
        except Exception as e:
            st.error(f"Error in proximity calculation: {str(e)}")
            import traceback
            st.error(traceback.format_exc())
            return None
    
    def analyze_vehicle_patterns(self, proximity_radius=100):
        """Analyze vehicle movement patterns and detect anomalies"""
        if self.vehicle_data is None or self.fuel_records is None:
            return None
        
        # First, generate site visits from GPS proximity
        st.info("🛰️ Calculating site visits from GPS coordinates...")
        site_visits_df = self.find_site_visits(proximity_radius)
        
        if site_visits_df is None or site_visits_df.empty:
            st.error("No site visits found within the specified radius")
            return None
        
        st.success(f"Found {len(site_visits_df)} site visits within {proximity_radius}m radius")
        
        anomalies = {
            'fake_entries': [],
            'unauthorized_visits': [],
            'suspicious_patterns': [],
            'site_visits': site_visits_df
        }
        
        try:
            # Find date columns in fuel records
            fuel_date_col = None
            fuel_site_col = None
            
            for col in self.fuel_records.columns:
                if pd.api.types.is_datetime64_any_dtype(self.fuel_records[col]):
                    fuel_date_col = col
                    break
            
            for col in self.fuel_records.columns:
                if 'site' in col.lower():
                    fuel_site_col = col
                    break
            
            if not fuel_date_col or not fuel_site_col:
                st.error(f"Required columns not found in fuel records. Date: {fuel_date_col}, Site: {fuel_site_col}")
                return None
            
            st.info(f"Using fuel columns - Date: {fuel_date_col}, Site: {fuel_site_col}")
            
            # Detect fake FMS entries (fuel records without corresponding vehicle visits)
            for idx, fuel_record in self.fuel_records.iterrows():
                site_id = fuel_record.get(fuel_site_col, '')
                fuel_date = fuel_record.get(fuel_date_col)
                
                if pd.isna(fuel_date) or pd.isna(site_id):
                    continue
                
                # Look for vehicle visits on the same date
                same_date_visits = site_visits_df[
                    (site_visits_df['site_id'] == site_id) &
                    (site_visits_df['visit_date'].dt.date == fuel_date.date())
                ]
                
                if same_date_visits.empty:
                    # Get fuel amount if available
                    fuel_amount = 0
                    for col in self.fuel_records.columns:
                        if any(keyword in col.lower() for keyword in ['amount', 'quantity', 'liter', 'litre', 'gallon']):
                            fuel_amount = fuel_record.get(col, 0)
                            break
                    
                    anomalies['fake_entries'].append({
                        'site_id': site_id,
                        'fuel_date': fuel_date.strftime('%Y-%m-%d'),
                        'fuel_amount': fuel_amount,
                        'risk_level': 'High'
                    })
            
            # Detect unauthorized visits (vehicle visits on non-fueling dates)
            for idx, visit in site_visits_df.iterrows():
                site_id = visit['site_id']
                visit_date = visit['visit_date']
                
                if pd.isna(visit_date):
                    continue
                
                # Check if there's a fuel record for this visit
                fuel_on_date = self.fuel_records[
                    (self.fuel_records[fuel_site_col] == site_id) &
                    (self.fuel_records[fuel_date_col].dt.date == visit_date.date())
                ]
                
                if fuel_on_date.empty:
                    anomalies['unauthorized_visits'].append({
                        'site_id': site_id,
                        'visit_date': visit_date.strftime('%Y-%m-%d'),
                        'vehicle_id': visit['vehicle_id'],
                        'distance_meters': visit['distance_meters'],
                        'risk_level': 'Medium'
                    })
            
            # Detect multiple visits on same day (suspicious pattern)
            daily_visits = site_visits_df.groupby(['site_id', site_visits_df['visit_date'].dt.date]).size()
            suspicious_days = daily_visits[daily_visits > 1]
            
            for (site_id, date), visit_count in suspicious_days.items():
                anomalies['suspicious_patterns'].append({
                    'site_id': site_id,
                    'date': date.strftime('%Y-%m-%d'),
                    'visit_count': visit_count,
                    'risk_level': 'Medium'
                })
            
            return anomalies
            
        except Exception as e:
            st.error(f"Error in analysis: {str(e)}")
            import traceback
            st.error(traceback.format_exc())
            return None
    
    def generate_insights(self, anomalies):
        """Generate insights and recommendations"""
        if not anomalies:
            return None
        
        insights = {
            'total_fake_entries': len(anomalies['fake_entries']),
            'total_unauthorized_visits': len(anomalies['unauthorized_visits']),
            'high_risk_sites': [],
            'recommendations': []
        }
        
        # Identify high-risk sites
        all_anomaly_sites = []
        for fake_entry in anomalies['fake_entries']:
            all_anomaly_sites.append(fake_entry['site_id'])
        for unauth_visit in anomalies['unauthorized_visits']:
            all_anomaly_sites.append(unauth_visit['site_id'])
        
        site_risk_count = pd.Series(all_anomaly_sites).value_counts()
        insights['high_risk_sites'] = site_risk_count.head(10).to_dict()
        
        # Generate recommendations
        if insights['total_fake_entries'] > 0:
            insights['recommendations'].append("Implement GPS tracking verification for fuel deliveries")
        if insights['total_unauthorized_visits'] > 0:
            insights['recommendations'].append("Install security cameras at high-risk cell sites")
        if len(insights['high_risk_sites']) > 0:
            insights['recommendations'].append("Conduct physical audits at frequently flagged sites")
        
        return insights

# Initialize the tracker
@st.cache_data
def get_tracker():
    return FuelPilferageTracker()

# Main Streamlit App
def main():
    st.markdown('<h1 class="main-header">⛽ Fuel Pilferage Tracker</h1>', unsafe_allow_html=True)
    
    tracker = get_tracker()
    
    # Sidebar for file uploads
    st.sidebar.header("📁 Upload Data Files")
    
    vehicle_file = st.sidebar.file_uploader(
        "1. Vehicle Tracking Report",
        type=['xlsx', 'xls'],
        help="Upload Excel file with vehicle movement data"
    )
    
    fuel_file = st.sidebar.file_uploader(
        "2. Fuel Poured Records",
        type=['xlsx', 'xls'],
        help="Upload Excel file with fuel delivery records"
    )
    
    coordinates_file = st.sidebar.file_uploader(
        "3. Cell Site Coordinates",
        type=['xlsx', 'xls'],
        help="Upload Excel file with cell site locations"
    )
    
    # Process uploaded files
    if vehicle_file and fuel_file and coordinates_file:
        with st.spinner("Loading and processing data..."):
            success, message = tracker.load_data(vehicle_file, fuel_file, coordinates_file)
            
            if success:
                st.success(message)
                
                # Preprocess data
                preprocess_success, preprocess_message = tracker.preprocess_data()
                if preprocess_success:
                    st.info(preprocess_message)
                    
                    # Display data summary
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.metric(
                            "Vehicle Records",
                            len(tracker.vehicle_data),
                            help="Total number of vehicle tracking records"
                        )
                    
                    with col2:
                        st.metric(
                            "Fuel Records",
                            len(tracker.fuel_records),
                            help="Total number of fuel delivery records"
                        )
                    
                    with col3:
                        st.metric(
                            "Cell Sites",
                            len(tracker.site_coordinates),
                            help="Total number of cell sites"
                        )
                    
                    # Data Preview Section
                    st.header("📋 Data Preview")
                    preview_tab1, preview_tab2, preview_tab3 = st.tabs(["Vehicle Data", "Fuel Records", "Site Coordinates"])
                    
                    with preview_tab1:
                        st.subheader("Vehicle Tracking Data Sample")
                        st.dataframe(tracker.vehicle_data.head(), use_container_width=True)
                        st.write("**Data Types:**")
                        st.write(tracker.vehicle_data.dtypes)
                    
                    with preview_tab2:
                        st.subheader("Fuel Records Sample")
                        st.dataframe(tracker.fuel_records.head(), use_container_width=True)
                        st.write("**Data Types:**")
                        st.write(tracker.fuel_records.dtypes)
                    
                    with preview_tab3:
                        st.subheader("Site Coordinates Sample")
                        st.dataframe(tracker.site_coordinates.head(), use_container_width=True)
                        st.write("**Data Types:**")
                        st.write(tracker.site_coordinates.dtypes)
                    
                    # Analysis section
                    st.header("🔍 Pilferage Analysis")
                    
                    # Proximity settings
                    col1, col2 = st.columns([1, 3])
                    with col1:
                        proximity_radius = st.number_input(
                            "Proximity Radius (meters)",
                            min_value=50,
                            max_value=500,
                            value=100,
                            step=10,
                            help="Distance threshold to consider a vehicle visit to a site"
                        )
                    
                    if st.button("Run Analysis", type="primary"):
                        with st.spinner("Analyzing GPS data and detecting anomalies..."):
                            anomalies = tracker.analyze_vehicle_patterns(proximity_radius)
                            
                            if anomalies:
                                insights = tracker.generate_insights(anomalies)
                                
                                # Show site visits summary
                                if 'site_visits' in anomalies and not anomalies['site_visits'].empty:
                                    st.success(f"📍 Detected {len(anomalies['site_visits'])} site visits within {proximity_radius}m radius")
                                    
                                    # Site visits preview
                                    with st.expander("🛰️ GPS-Based Site Visits Preview"):
                                        st.dataframe(
                                            anomalies['site_visits'][['vehicle_id', 'site_id', 'visit_date', 'distance_meters']].head(20),
                                            use_container_width=True
                                        )
                                
                                # Display key metrics
                                col1, col2, col3 = st.columns(3)
                                
                                with col1:
                                    st.markdown(f"""
                                    <div class="alert-high">
                                        <h3>🚨 Fake Entries</h3>
                                        <h2>{insights['total_fake_entries']}</h2>
                                        <p>Fuel records without vehicle visits</p>
                                    </div>
                                    """, unsafe_allow_html=True)
                                
                                with col2:
                                    st.markdown(f"""
                                    <div class="alert-medium">
                                        <h3>⚠️ Unauthorized Visits</h3>
                                        <h2>{insights['total_unauthorized_visits']}</h2>
                                        <p>Vehicle visits without fuel delivery</p>
                                    </div>
                                    """, unsafe_allow_html=True)
                                
                                with col3:
                                    suspicious_count = len(anomalies.get('suspicious_patterns', []))
                                    st.markdown(f"""
                                    <div class="alert-medium">
                                        <h3>🔍 Suspicious Patterns</h3>
                                        <h2>{suspicious_count}</h2>
                                        <p>Multiple visits on same day</p>
                                    </div>
                                    """, unsafe_allow_html=True)
                                
                                # Detailed anomalies
                                st.subheader("📋 Detailed Findings")
                                
                                tab1, tab2, tab3, tab4 = st.tabs(["🚨 Fake Entries", "⚠️ Unauthorized Visits", "🔍 Suspicious Patterns", "🗺️ GPS Visualization"])
                                
                                with tab1:
                                    if anomalies['fake_entries']:
                                        fake_df = pd.DataFrame(anomalies['fake_entries'])
                                        st.dataframe(
                                            fake_df,
                                            use_container_width=True,
                                            hide_index=True
                                        )
                                        
                                        # Visualization
                                        fig = px.bar(
                                            fake_df.groupby('site_id')['fuel_amount'].sum().reset_index(),
                                            x='site_id',
                                            y='fuel_amount',
                                            title="Suspected Fake Fuel Entries by Site",
                                            color='fuel_amount',
                                            color_continuous_scale='Reds'
                                        )
                                        st.plotly_chart(fig, use_container_width=True)
                                    else:
                                        st.info("No fake entries detected.")
                                
                                with tab2:
                                    if anomalies['unauthorized_visits']:
                                        unauth_df = pd.DataFrame(anomalies['unauthorized_visits'])
                                        st.dataframe(
                                            unauth_df,
                                            use_container_width=True,
                                            hide_index=True
                                        )
                                        
                                        # Visualization
                                        visit_counts = unauth_df.groupby('site_id').size().reset_index(name='visit_count')
                                        fig = px.bar(
                                            visit_counts,
                                            x='site_id',
                                            y='visit_count',
                                            title="Unauthorized Visits by Site",
                                            color='visit_count',
                                            color_continuous_scale='Oranges'
                                        )
                                        st.plotly_chart(fig, use_container_width=True)
                                    else:
                                        st.info("No unauthorized visits detected.")
                                
                                with tab3:
                                    if anomalies.get('suspicious_patterns'):
                                        suspicious_df = pd.DataFrame(anomalies['suspicious_patterns'])
                                        st.dataframe(
                                            suspicious_df,
                                            use_container_width=True,
                                            hide_index=True
                                        )
                                        
                                        fig = px.bar(
                                            suspicious_df,
                                            x='site_id',
                                            y='visit_count',
                                            title="Multiple Visits on Same Day",
                                            color='visit_count',
                                            color_continuous_scale='Purples'
                                        )
                                        st.plotly_chart(fig, use_container_width=True)
                                    else:
                                        st.info("No suspicious patterns detected.")
                                
                                with tab4:
                                    if 'site_visits' in anomalies and not anomalies['site_visits'].empty:
                                        st.subheader("GPS Tracking Visualization")
                                        
                                        # Create map centered on average coordinates
                                        visits_df = anomalies['site_visits']
                                        center_lat = visits_df['site_lat'].mean()
                                        center_lon = visits_df['site_lon'].mean()
                                        
                                        m = folium.Map(location=[center_lat, center_lon], zoom_start=10)
                                        
                                        # Add site markers
                                        for _, site in tracker.site_coordinates.iterrows():
                                            site_lat_col = None
                                            site_lon_col = None
                                            site_id_col = None
                                            
                                            for col in tracker.site_coordinates.columns:
                                                col_lower = col.lower()
                                                if 'lat' in col_lower and site_lat_col is None:
                                                    site_lat_col = col
                                                elif 'lon' in col_lower and site_lon_col is None:
                                                    site_lon_col = col
                                                elif 'site' in col_lower:
                                                    site_id_col = col
                                            
                                            if site_lat_col and site_lon_col:
                                                folium.Marker(
                                                    [site[site_lat_col], site[site_lon_col]],
                                                    popup=f"Site: {site.get(site_id_col, 'Unknown')}",
                                                    icon=folium.Icon(color='blue', icon='info-sign')
                                                ).add_to(m)
                                                
                                                # Add proximity circle
                                                folium.Circle(
                                                    location=[site[site_lat_col], site[site_lon_col]],
                                                    radius=proximity_radius,
                                                    popup=f"{proximity_radius}m radius",
                                                    color='blue',
                                                    fillOpacity=0.1
                                                ).add_to(m)
                                        
                                        # Add vehicle visit markers
                                        for _, visit in visits_df.head(100).iterrows():  # Limit to 100 for performance
                                            folium.Marker(
                                                [visit['vehicle_lat'], visit['vehicle_lon']],
                                                popup=f"Vehicle: {visit['vehicle_id']}<br>Distance: {visit['distance_meters']:.1f}m",
                                                icon=folium.Icon(color='red', icon='car', prefix='fa')
                                            ).add_to(m)
                                        
                                        folium_static(m)
                                        
                                        st.info(f"Showing up to 100 vehicle visits out of {len(visits_df)} total visits")
                                    else:
                                        st.info("No GPS visit data available for visualization.")
                                
                                # Recommendations
                                st.subheader("💡 Recommendations")
                                for i, recommendation in enumerate(insights['recommendations'], 1):
                                    st.write(f"{i}. {recommendation}")
                            
                            else:
                                st.error("Unable to perform analysis. Please check your data format and GPS coordinates.")
                
                else:
                    st.error(preprocess_message)
            else:
                st.error(message)
    
    else:
        st.info("👆 Please upload all three Excel files to begin analysis")
        
        # Show expected data format
        with st.expander("📖 Expected Data Format"):
            st.markdown("""
            **Vehicle Tracking Report should contain:**
            - Vehicle ID
            - Site ID
            - Visit Date/Timestamp
            - GPS Coordinates (optional)
            
            **Fuel Poured Records should contain:**
            - Site ID
            - Fueling Date
            - Fuel Amount
            - Vehicle ID (optional)
            
            **Cell Site Coordinates should contain:**
            - Site ID
            - Latitude
            - Longitude
            - Site Name (optional)
            """)

    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: #666;'>
            <p>Fuel Pilferage Tracker v1.0 | Built with Streamlit | Ready for RAG Enhancement</p>
        </div>
        """,
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()