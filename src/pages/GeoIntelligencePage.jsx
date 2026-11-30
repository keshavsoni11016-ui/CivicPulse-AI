import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import { AlertTriangle, MapPin } from 'lucide-react';
import { api } from '../services/api';
import { Card, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge } from '../components/UIPrimitives';

export default function GeoIntelligencePage() {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const layerGroupRef = useRef(null);

  const [geoData, setGeoData] = useState(null);
  const [facets, setFacets] = useState({ departments: [], categories: [] });
  const [filters, setFilters] = useState({ department: '', category: '', date_from: '', date_to: '' });
  const [selectedPoint, setSelectedPoint] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api.getComplaints({ page: 1, page_size: 1 }).then((res) => {
      if (res?.facets) setFacets(res.facets);
    }).catch(() => {});
  }, []);

  const loadGeo = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getHotspots(filters);
      setGeoData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGeo();
  }, [filters.department, filters.category, filters.date_from, filters.date_to]);

  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;
    const map = L.map(mapContainerRef.current).setView([18.531, 73.855], 12);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);
    const group = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    const map = mapInstanceRef.current;
    if (!group || !map || !geoData) return;
    group.clearLayers();

    // Cluster & hotspot rings
    (geoData.hotspots || []).forEach((hs) => {
      L.circle([hs.centroid_lat, hs.centroid_lon], {
        radius: 380,
        color: hs.is_cross_department ? '#f43f5e' : '#f59e0b',
        fillColor: hs.is_cross_department ? '#f43f5e' : '#f59e0b',
        fillOpacity: 0.16,
        weight: 2,
      })
        .bindPopup(
          `<strong>${hs.hotspot_id} (${hs.severity})</strong><br/>${hs.ward}<br/>${hs.complaint_count} complaints across ${hs.departments_count} dept(s)`
        )
        .addTo(group);
    });

    (geoData.cluster_markers || []).forEach((clu) => {
      L.circleMarker([clu.latitude, clu.longitude], {
        radius: 10,
        color: '#22d3ee',
        fillColor: '#0891b2',
        fillOpacity: 0.7,
        weight: 2,
      })
        .bindPopup(`<strong>${clu.cluster_code}</strong><br/>${clu.title}<br/>${clu.complaint_count} records`)
        .addTo(group);
    });

    // Individual complaint points with valid coordinates
    const pts = geoData.valid_points || [];
    pts.forEach((pt) => {
      const marker = L.circleMarker([pt.latitude, pt.longitude], {
        radius: 5,
        color: pt.status === 'Reopened' || pt.status === 'Escalated' ? '#fb7185' : '#38bdf8',
        fillColor: pt.status === 'Reopened' || pt.status === 'Escalated' ? '#e11d48' : '#0284c7',
        fillOpacity: 0.85,
        weight: 1,
      });
      marker.on('click', () => setSelectedPoint(pt));
      marker.bindTooltip(`${pt.complaint_id} (${pt.department})`);
      marker.addTo(group);
    });

    if (pts.length > 0) {
      const bounds = L.latLngBounds(pts.map((p) => [p.latitude, p.longitude]));
      map.fitBounds(bounds, { padding: [30, 30], maxZoom: 13 });
    }
  }, [geoData]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Geographic Intelligence"
        subtitle="Leaflet & OpenStreetMap spatial clustering, hotspot overlays, and ward-level density. Records lacking GPS coordinates are handled transparently."
      />

      <Card>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <select
            value={filters.department}
            onChange={(e) => setFilters({ ...filters, department: e.target.value })}
            className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-slate-200"
          >
            <option value="">All Departments</option>
            {facets.departments.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
          <select
            value={filters.category}
            onChange={(e) => setFilters({ ...filters, category: e.target.value })}
            className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-slate-200"
          >
            <option value="">All Categories</option>
            {facets.categories.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <input
            type="date"
            value={filters.date_from}
            onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
            className="px-3 py-2 rounded-lg bg-[#070b14] border border-slate-700 text-slate-200"
          />
          <button
            onClick={() => setFilters({ department: '', category: '', date_from: '', date_to: '' })}
            className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200"
          >
            Reset Map Filters
          </button>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={loadGeo} />}

      {geoData?.missing_coord_records?.length > 0 && (
        <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/25 flex items-start gap-2.5 text-xs text-amber-200">
          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <span>
            <strong>{geoData.missing_coord_records.length}</strong> complaint(s) lack GPS coordinates in the source data. Precise map markers are omitted for those records rather than inventing coordinates; they remain counted in ward-level density below.
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card
          title="Interactive Spatial Map (OpenStreetMap)"
          subtitle={`${geoData?.valid_points?.length || 0} geocoded markers · ${geoData?.hotspots?.length || 0} hotspots`}
          className="xl:col-span-2"
        >
          <div ref={mapContainerRef} className="w-full h-[460px] rounded-xl overflow-hidden border border-slate-800" />
        </Card>

        <div className="space-y-4">
          <Card title="Selected Complaint Marker">
            {selectedPoint ? (
              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-cyan-300 font-semibold">{selectedPoint.complaint_id}</span>
                  <StatusBadge value={selectedPoint.status} />
                </div>
                <div className="text-slate-200 font-medium">{selectedPoint.department} — {selectedPoint.category}</div>
                <div className="text-slate-400">{selectedPoint.ward} ({selectedPoint.locality})</div>
                <p className="text-slate-300 pt-1">{selectedPoint.description}</p>
                <div className="text-[11px] font-mono text-slate-500">
                  Coords: {selectedPoint.latitude}, {selectedPoint.longitude}
                </div>
              </div>
            ) : (
              <div className="text-xs text-slate-400 flex items-center gap-2 py-4">
                <MapPin className="w-4 h-4 text-cyan-400" />
                Click any marker on the map to inspect complaint details.
              </div>
            )}
          </Card>

          <Card title="Detected Spatial Hotspots">
            {loading ? (
              <LoadingSkeleton rows={3} />
            ) : (
              <div className="space-y-2.5 max-h-64 overflow-y-auto">
                {(geoData?.hotspots || []).map((hs) => (
                  <div key={hs.hotspot_id} className="p-2.5 rounded-lg bg-[#090e1a] border border-slate-800 text-xs">
                    <div className="flex justify-between items-center">
                      <span className="font-mono text-cyan-300">{hs.hotspot_id} · {hs.ward}</span>
                      <StatusBadge value={hs.severity} />
                    </div>
                    <div className="text-slate-400 mt-1">
                      {hs.complaint_count} complaints · {hs.departments.join(', ')}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>

      <Card title="Ward-Level Complaint Density & Geo Coverage">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="pb-2 pr-3">Ward</th>
                <th className="pb-2 pr-3">Total Complaints</th>
                <th className="pb-2 pr-3">Geocoded</th>
                <th className="pb-2 pr-3">Missing GPS</th>
                <th className="pb-2 pr-3">Geo Coverage</th>
                <th className="pb-2">Unresolved / Reopened</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(geoData?.ward_density || []).map((w) => (
                <tr key={w.ward}>
                  <td className="py-2.5 pr-3 font-medium text-slate-200">{w.ward}</td>
                  <td className="py-2.5 pr-3 tabular-nums">{w.total_complaints}</td>
                  <td className="py-2.5 pr-3 tabular-nums text-emerald-300">{w.valid_coord_complaints}</td>
                  <td className="py-2.5 pr-3 tabular-nums text-amber-300">{w.missing_coord_complaints}</td>
                  <td className="py-2.5 pr-3 tabular-nums">{w.geo_coverage_pct}%</td>
                  <td className="py-2.5 tabular-nums text-rose-300">{w.unresolved_or_reopened}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
