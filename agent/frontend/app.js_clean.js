map.on('click', async (e) => {
    const { lat, lng } = e.latlng;

    // Clear previous tactical markers
    if (markers.patient) map.removeLayer(markers.patient);
    if (markers.hospital) map.removeLayer(markers.hospital);
    if (markers.ambulance) map.removeLayer(markers.ambulance);
    if (markers.route) map.removeLayer(markers.route);

    // Initial markers for better UX
    markers.patient = L.marker([lat, lng], { icon: icons.patient })
        .addTo(map)
        .bindPopup("Emergency Location")
        .openPopup();

    const emergencyType = document.getElementById('emergencyType').value;
    const severity = parseInt(document.getElementById('severity').value);

    const payload = {
        latitude: lat,
        longitude: lng,
        emergency_type: emergencyType,
        severity: severity,
        patient_age: 45
    };

    try {
        const resp = await fetch(`${API_URL}/emergency`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (!resp.ok) throw new Error(`Server status: ${resp.status}`);
        const data = await resp.json();

        // 1. Display Hospital
        const hasHospital = data.best_hospital && data.best_hospital.latitude;
        if (hasHospital) {
            markers.hospital = L.marker([data.best_hospital.latitude, data.best_hospital.longitude], { icon: icons.hospital })
                .addTo(map)
                .bindPopup(`<b>${data.best_hospital.name}</b><br>ETA: ${data.best_hospital.eta_minutes} min`);
        }

        // 2. Display Ambulance
        if (data.dispatch_info && data.dispatch_info.ambulance_lat) {
            markers.ambulance = L.marker(
                [data.dispatch_info.ambulance_lat, data.dispatch_info.ambulance_lng],
                { icon: icons.ambulance }
            ).addTo(map).bindPopup(`${data.dispatch_info.ambulance_assigned} en route`);
        }

        // 3. Tactical Path Rendering (Geometric Logic)
        const patientLatLng = L.latLng(parseFloat(lat).toFixed(6), parseFloat(lng).toFixed(6));
        markers.route = L.layerGroup().addTo(map);

        if (data.route_polyline) {
            const roadPoints = decodePolyline(data.route_polyline).map(p => L.latLng(p[0], p[1]));

            if (roadPoints.length > 0) {
                // Main Road segments
                L.polyline(roadPoints, {
                    color: '#ff4757', weight: 8, opacity: 1.0, lineJoin: 'round', smoothFactor: 0
                }).addTo(markers.route);

                // Patient Connector
                L.polyline([patientLatLng, roadPoints[0]], {
                    color: '#ff4757', weight: 4, opacity: 0.8, dashArray: '5, 10'
                }).addTo(markers.route);

                // Hospital Connector
                if (hasHospital) {
                    const hospLatLng = L.latLng(data.best_hospital.latitude, data.best_hospital.longitude);
                    L.polyline([roadPoints[roadPoints.length - 1], hospLatLng], {
                        color: '#ff4757', weight: 4, opacity: 0.8, dashArray: '5, 10'
                    }).addTo(markers.route);
                }

                // Ambulance Tactical Path (Blue)
                if (data.dispatch_info && data.dispatch_info.ambulance_lat) {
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
            map.fitBounds(markers.route.getBounds().pad(0.2), { animate: true });
        }

        // 4. Populate Sidebar Response
        updateSidebar(data);

    } catch (e) {
        console.error("Tactical Core Error:", e);
        document.getElementById('responseContent').innerHTML = `
            <div style="background: #fee2e2; color: #dc2626; padding: 15px; border-radius: 8px;">
                <strong>🚨 Dispatch System Timeout</strong><br>
                ${e.message}<br>
                <small>Attempting reconnection... please retry click.</small>
            </div>
        `;
    }
});

function drawDirectFallback(patientLatLng, data, hasHospital) {
    if (hasHospital) {
        const hospLatLng = L.latLng(data.best_hospital.latitude, data.best_hospital.longitude);
        L.polyline([patientLatLng, hospLatLng], {
            color: '#ff4757', weight: 8, opacity: 0.8, dashArray: '10, 10'
        }).addTo(markers.route);

        if (data.dispatch_info && data.dispatch_info.ambulance_lat) {
            const ambLatLng = L.latLng(data.dispatch_info.ambulance_lat, data.dispatch_info.ambulance_lng);
            L.polyline([ambLatLng, patientLatLng], {
                color: '#2563eb', weight: 5, opacity: 0.8, dashArray: '10, 15'
            }).addTo(markers.route);
        }
    }
}

function updateSidebar(data) {
    document.getElementById('response').style.display = 'block';
    const explainHTML = (data.decision_explanation || data.agent_explanation || "").split('\n').map(l => `<li>${l}</li>`).join('');
    const trafficLabel = data.traffic_level || 'NORMAL';

    let errorAlert = "";
    if (data.error_detail) {
        errorAlert = `<div style="background: #fee2e2; color: #dc2626; padding: 10px; border-radius: 4px; margin-bottom: 10px;">${data.error_detail}</div>`;
    }

    document.getElementById('responseContent').innerHTML = `
        ${errorAlert}
        <div class="metric"><span class="metric-label">Traffic:</span><span class="badge badge-error">${trafficLabel}</span></div>
        <div class="metric"><span class="metric-label">Hospital:</span><b>${data.best_hospital ? data.best_hospital.name : 'Searching...'}</b></div>
        <hr>
        <h4 style="margin-bottom: 8px;">🧠 AI Dispatch Plan</h4>
        <ul style="padding-left: 20px; font-size: 0.85rem;">${explainHTML}</ul>
    `;
}
