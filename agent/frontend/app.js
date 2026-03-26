// ============================================================
// UDIA Frontend - Live Emergency Map
// ============================================================

const API_URL = window.UDIA_API_URL || (window.location.hostname === 'localhost'
    ? 'http://localhost:8089'
    : window.location.origin);


// Polyline decoder function for Google Maps encoded polylines
function decodePolyline(str, precision) {
    let index = 0, lat = 0, lng = 0, coordinates = [], shift = 0, result = 0, byte = null, latitude_change, longitude_change, factor = Math.pow(10, Number.isInteger(precision) ? precision : 5);

    while (index < str.length) {
        byte = null;
        shift = 0;
        result = 0;

        do {
            byte = str.charCodeAt(index++) - 63;
            result |= (byte & 0x1f) << shift;
            shift += 5;
        } while (byte >= 0x20);

        latitude_change = ((result & 1) ? ~(result >> 1) : (result >> 1));
        shift = result = 0;

        do {
            byte = str.charCodeAt(index++) - 63;
            result |= (byte & 0x1f) << shift;
            shift += 5;
        } while (byte >= 0x20);

        longitude_change = ((result & 1) ? ~(result >> 1) : (result >> 1));

        lat += latitude_change;
        lng += longitude_change;

        coordinates.push([lat / factor, lng / factor]);
    }
    return coordinates;
}

// Initialize map centered on Thane, Mumbai
const map = L.map('map').setView([19.2183, 72.9781], 12);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
}).addTo(map);

// Real-time Traffic Layer (Google Maps via GoogleMutant)
let trafficLayer = null;
function initTraffic() {
    try {
        // Multi-stage verification of functional constructors
        const mapsReady = window.google && window.google.maps && window.google.maps.TrafficLayer;
        const pluginReady = L.gridLayer && L.gridLayer.googleMutant;

        if (mapsReady && pluginReady) {
            console.log("Initializing UDIA Visual Core...");
            trafficLayer = L.gridLayer.googleMutant({
                type: 'roadmap',
                maxZoom: 21
            }).addTo(map);

            // Add traffic overlay using the specific constructor NAME string
            trafficLayer.addGoogleLayer('TrafficLayer');
            console.log("Traffic Layer Active ✅");
        } else {
            console.log("Warming up Google Maps runtime...");
            setTimeout(initTraffic, 2000);
        }
    } catch (e) {
        console.warn("Visual Core deferred:", e.message);
        setTimeout(initTraffic, 3000);
    }
}
// Initial base delay to let the browser process gmaps scripts
setTimeout(initTraffic, 1500);

let markers = {
    patient: null,
    hospital: null,
    ambulance: null,
    route: null
};

// Icons
// Icons with high-visibility tactical anchors
const icons = {
    patient: L.divIcon({
        className: 'patient-marker',
        html: '<div style="font-size: 36px; width: 40px; text-align: center;">🚨</div>',
        iconSize: [40, 40],
        iconAnchor: [20, 40]
    }),
    hospital: L.divIcon({
        className: 'hospital-marker',
        html: '<div style="font-size: 36px; width: 40px; text-align: center;">🏥</div>',
        iconSize: [40, 40],
        iconAnchor: [20, 40]
    }),
    ambulance: L.divIcon({
        className: 'ambulance-marker',
        html: '<div style="font-size: 36px; width: 40px; text-align: center;">🚑</div>',
        iconSize: [40, 40],
        iconAnchor: [20, 40]
    })
};

// Update severity display
document.getElementById('severity').addEventListener('input', (e) => {
    document.getElementById('severityVal').textContent = e.target.value;
});

// Load traffic and fleet status on startup
async function loadSystemStatus() {
    try {
        // Traffic Status
        const traffic = await fetch(`${API_URL}/traffic-status`).then(r => r.json());
        document.getElementById('trafficStatus').style.display = 'block';
        document.getElementById('trafficStatus').innerHTML = `
            <h3>🚦 Traffic Status</h3>
            <div class="metric"><span class="metric-label">Level:</span><span class="badge badge-${traffic.traffic_level.toLowerCase()}">${traffic.traffic_level}</span></div>
            <div class="metric"><span class="metric-label">Factor:</span><span>${traffic.traffic_factor}x</span></div>
            <div class="metric"><span class="metric-label">Condition:</span><span>${traffic.description}</span></div>
        `;

        // Fleet Status
        const fleet = await fetch(`${API_URL}/fleet-status`).then(r => r.json());
        document.getElementById('fleetStatus').style.display = 'block';
        const ambulanceHTML = fleet.ambulances.map(a =>
            `<li><strong>${a.id}</strong> - ${a.driver} (${a.status === 'available' ? '✅ Available' : '⏳ Busy'})</li>`
        ).join('');
        document.getElementById('fleetStatus').innerHTML = `
            <h3>🚑 Ambulance Fleet</h3>
            <div class="metric">
                <span class="metric-label">Available:</span>
                <span><strong>${fleet.available_ambulances}</strong> / ${fleet.total_ambulances}</span>
            </div>
            <ul class="ambulance-list">${ambulanceHTML}</ul>
        `;
    } catch (err) {
        console.error('Error loading system status:', err);
    }
}

loadSystemStatus();
setInterval(loadSystemStatus, 30000);  // Refresh every 30s

// Handle map clicks
map.on('click', async (e) => {
    const { lat, lng } = e.latlng;

    // Reset visual layers
    if (markers.patient) map.removeLayer(markers.patient);
    if (markers.hospital) map.removeLayer(markers.hospital);
    if (markers.ambulance) map.removeLayer(markers.ambulance);
    if (markers.route) map.removeLayer(markers.route);

    // Initial marker feedback
    markers.patient = L.marker([lat, lng], { icon: icons.patient })
        .addTo(map)
        .bindPopup("Searching for resources...")
        .openPopup();

    const payload = {
        latitude: lat,
        longitude: lng,
        emergency_type: document.getElementById('emergencyType').value,
        severity: parseInt(document.getElementById('severity').value),
        patient_age: 45
    };

    try {
        const resp = await fetch(`${API_URL}/emergency`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (!resp.ok) throw new Error(`Dispatch Node Error: ${resp.status}`);
        const data = await resp.json();

        // 1. Plot Hospital
        const hasHospital = data.best_hospital && data.best_hospital.latitude;
        if (hasHospital) {
            markers.hospital = L.marker([data.best_hospital.latitude, data.best_hospital.longitude], { icon: icons.hospital })
                .addTo(map)
                .bindPopup(`<b>${data.best_hospital.name}</b><br>ETA: ${data.best_hospital.eta_minutes} min`);
        }

        // 2. Plot Ambulance
        if (data.dispatch_info && data.dispatch_info.ambulance_lat) {
            markers.ambulance = L.marker(
                [data.dispatch_info.ambulance_lat, data.dispatch_info.ambulance_lng],
                { icon: icons.ambulance }
            ).addTo(map).bindPopup(`${data.dispatch_info.ambulance_assigned} en route`);
        }

        // 3. Tactical Path Geometry
        const patientLatLng = L.latLng(parseFloat(lat).toFixed(6), parseFloat(lng).toFixed(6));
        markers.route = L.featureGroup().addTo(map);

        if (data.route_polyline) {
            const roadPoints = decodePolyline(data.route_polyline).map(p => L.latLng(p[0], p[1]));

            if (roadPoints.length > 0) {
                // Main Road segments
                L.polyline(roadPoints, {
                    color: '#ff4757', weight: 8, opacity: 1.0, lineJoin: 'round', smoothFactor: 0
                }).addTo(markers.route);

                // Patient Start Connector (Dashed)
                L.polyline([patientLatLng, roadPoints[0]], {
                    color: '#ff4757', weight: 4, opacity: 0.8, dashArray: '5, 10'
                }).addTo(markers.route);

                // Hospital End Connector (Dashed)
                if (hasHospital) {
                    const hospLatLng = L.latLng(data.best_hospital.latitude, data.best_hospital.longitude);
                    L.polyline([roadPoints[roadPoints.length - 1], hospLatLng], {
                        color: '#ff4757', weight: 4, opacity: 0.8, dashArray: '5, 10'
                    }).addTo(markers.route);
                }

                // D. Ambulance Tactical Path (Road Snapped + Dashed)
                if (data.ambulance_route_polyline) {
                    const ambPoints = decodePolyline(data.ambulance_route_polyline).map(p => L.latLng(p[0], p[1]));
                    L.polyline(ambPoints, {
                        color: '#2563eb', weight: 6, opacity: 0.8, dashArray: '10, 15', lineJoin: 'round', smoothFactor: 0
                    }).addTo(markers.route);
                } else if (data.dispatch_info && data.dispatch_info.ambulance_lat) {
                    const ambLatLng = L.latLng(data.dispatch_info.ambulance_lat, data.dispatch_info.ambulance_lng);
                    L.polyline([ambLatLng, patientLatLng], {
                        color: '#2563eb', weight: 5, opacity: 0.8, dashArray: '10, 15'
                    }).addTo(markers.route);
                }
            } else {
                drawDirectFallback(patientLatLng, data, hasHospital);
            }
        } else if (hasHospital) {
            drawDirectFallback(patientLatLng, data, hasHospital);
        }

        if (markers.route.getLayers().length > 0) {
            map.fitBounds(markers.route.getBounds().pad(0.1), { animate: true });
        }

        // 4. Update UI State
        if (markers.patient) markers.patient.setPopupContent("Emergency Location Locked").openPopup();
        updateSidebarUI(data);

    } catch (err) {
        console.error("UDIA Dispatch Error:", err);
        alert(`Communication Failure: ${err.message}`);
    }
});

function drawDirectFallback(patientLatLng, data, hasHospital) {
    if (hasHospital) {
        const hospLatLng = L.latLng(data.best_hospital.latitude, data.best_hospital.longitude);
        L.polyline([patientLatLng, hospLatLng], {
            color: '#ff4757', weight: 8, opacity: 0.8, dashArray: '10, 10'
        }).addTo(markers.route);

        // Ambulance path in fallback mode
        if (data.ambulance_route_polyline) {
            const ambPoints = decodePolyline(data.ambulance_route_polyline).map(p => L.latLng(p[0], p[1]));
            L.polyline(ambPoints, {
                color: '#2563eb', weight: 6, opacity: 0.8, dashArray: '10, 15'
            }).addTo(markers.route);
        } else if (data.dispatch_info && data.dispatch_info.ambulance_lat) {
            const ambLatLng = L.latLng(data.dispatch_info.ambulance_lat, data.dispatch_info.ambulance_lng);
            L.polyline([ambLatLng, patientLatLng], {
                color: '#2563eb', weight: 5, opacity: 0.8, dashArray: '10, 15'
            }).addTo(markers.route);
        }
    }
}

function updateSidebarUI(data) {
    document.getElementById('response').style.display = 'block';
    const explanation = data.agent_explanation || (data.decision_explanation ? data.decision_explanation.join(' ') : "Resource allocation confirmed.");
    const trafficLabel = data.traffic_condition || data.traffic_level || 'NORMAL';
    const systemHTML = (data.system_status || []).map(s => `<li>${s}</li>`).join('');

    let errorBlock = "";
    if (data.error_detail) {
        errorBlock = `<div style="background:#fee2e2;color:#dc2626;padding:12px;border-radius:4px;margin-bottom:15px;font-size:0.85rem;border:1px solid #fecaca;">${data.error_detail}</div>`;
    }

    document.getElementById('responseContent').innerHTML = `
        ${errorBlock}
        <div style="background: rgba(37, 99, 235, 0.1); border: 1px solid rgba(37, 99, 235, 0.2); padding: 12px; border-radius: 8px; margin-bottom: 16px;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <span style="font-weight:bold; font-size:0.8rem; color:#2563eb;">DISPATCH STATUS</span>
                <span class="badge badge-success">ACTIVE</span>
            </div>
            <div class="metric" style="margin:0;"><span class="metric-label">Network:</span><span>PROXIED (SSE)</span></div>
            <div class="metric" style="margin:0;"><span class="metric-label">Traffic:</span><span class="badge badge-error">${trafficLabel}</span></div>
        </div>

        <h4 style="margin-bottom:12px; display:flex; align-items:center; gap:8px;">
            <span style="font-size:1.2rem;">🧠</span> AI Dispatch Intelligence
        </h4>
        <div style="font-size:0.95rem; line-height:1.6; color: #374151; background:#f9fafb; padding:15px; border-radius:8px; border:1px solid #e5e7eb;">
            ${formatDispatchText(explanation)}
        </div>
        
        ${systemHTML ? `
        <div style="margin-top:20px;">
            <h4 style="margin-bottom:8px; font-size:0.8rem; color:#6b7280;">⚡ CLUSTER TELEMETRY</h4>
            <ul style="padding-left:18px; font-size:0.8rem; color:#6b7280; line-height:1.5;">${systemHTML}</ul>
        </div>
        ` : ''}
        
        <button class="btn" style="margin-top:20px; width:100%;" onclick="window.open('${data.maps_navigation_url}', '_blank')">🚀 Launch Live Navigation</button>
    `;
}

function formatDispatchText(text) {
    if (!text) return "";
    return text
        .replace(/\*\*(.*?)\*\*/g, '<b>$1</b>') // Convert **bold** to <b>
        .replace(/\n/g, '<br>')               // Convert \n to <br>
        .split(/(?=[🚨🏥🚑💡])/)               // Split by icons to add spacing
        .join('<div style="margin-top:12px;"></div>'); // Add gap between sections
}

console.log('UDIA Dashboard Interaction Locked ✅');
