"""WGSL shaders for stylized 3D shading, shadows, MRT G-buffer, and Pass 3 line-art."""

from __future__ import annotations

SHADOW_WGSL = """
struct ShadowScene {
    light_vp: mat4x4<f32>,
};

struct ShadowObject {
    model: mat4x4<f32>,
};

@group(0) @binding(0) var<uniform> shadow_scene: ShadowScene;
@group(1) @binding(0) var<uniform> shadow_obj: ShadowObject;

struct VertexIn {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

@vertex
fn vs_shadow(in: VertexIn) -> @builtin(position) vec4<f32> {
    let world_pos = shadow_obj.model * vec4<f32>(in.position, 1.0);
    return shadow_scene.light_vp * world_pos;
}
"""

INVERTED_HULL_WGSL = """
struct HullScene {
    view_proj: mat4x4<f32>,
    ink_color: vec4<f32>,   // linear rgb + alpha
    hull_params: vec4<f32>, // x = width
};

struct HullObject {
    model: mat4x4<f32>,
};

@group(0) @binding(0) var<uniform> hull_scene: HullScene;
@group(1) @binding(0) var<uniform> hull_obj: HullObject;

struct VertexIn {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

struct FragOut {
    @location(0) color: vec4<f32>,
    @location(1) gbuffer: vec4<f32>,
};

@vertex
fn vs_hull(in: VertexIn) -> @builtin(position) vec4<f32> {
    let extruded = in.position + normalize(in.normal) * hull_scene.hull_params.x;
    let world_pos = hull_obj.model * vec4<f32>(extruded, 1.0);
    return hull_scene.view_proj * world_pos;
}

@fragment
fn fs_hull() -> FragOut {
    var out: FragOut;
    out.color = hull_scene.ink_color;
    out.gbuffer = vec4<f32>(0.0, 0.0, 1.0, 0.0);
    return out;
}
"""

STYLIZED_MAIN_WGSL = """
struct SceneUniforms {
    view_proj: mat4x4<f32>,
    light_vp: mat4x4<f32>,
    camera_pos: vec4<f32>,        // xyz = camera world pos, w = shadows_enabled (0/1)
    key_light_dir: vec4<f32>,     // xyz = normalized dir toward light, w = key_intensity
    key_light_color: vec4<f32>,   // rgb = linear color, w = shadow_bias
    ambient_color: vec4<f32>,     // rgb = linear color, w = ambient_intensity
    shadow_tint: vec4<f32>,       // rgb = linear stylized shadow tint, w = shadow_strength
    point_light_pos: vec4<f32>,   // xyz = pos, w = point_intensity
    point_light_color: vec4<f32>, // rgb = linear color, w = point_radius
};

struct ObjectUniforms {
    model: mat4x4<f32>,
    normal_matrix: mat4x4<f32>,
    base_color: vec4<f32>,        // rgb = linear base color, a = opacity
    secondary_color: vec4<f32>,   // rgb = linear secondary/rim color, a = rim_strength
    material_params: vec4<f32>,   // x = style (0=flat, 1=gradient, 2=toon), y = toon_steps, z = use_tex, w = grad_min_y
    bounds_params: vec4<f32>,     // x = grad_max_y, y = spec_strength, z = receive_shadows, w = object_id_norm
};

@group(0) @binding(0) var<uniform> scene: SceneUniforms;
@group(0) @binding(1) var shadow_map: texture_depth_2d;
@group(0) @binding(2) var shadow_sampler: sampler_comparison;

@group(1) @binding(0) var<uniform> obj: ObjectUniforms;
@group(1) @binding(1) var albedo_tex: texture_2d<f32>;
@group(1) @binding(2) var albedo_sampler: sampler;

struct VertexIn {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

struct VertexOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) world_pos: vec3<f32>,
    @location(1) world_normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
};

struct FragmentOut {
    @location(0) color: vec4<f32>,
    @location(1) gbuffer: vec4<f32>, // xy = oct normal, z = linear cam dist, w = object_id
};

@vertex
fn vs_main(in: VertexIn) -> VertexOut {
    var out: VertexOut;
    let world_pos = obj.model * vec4<f32>(in.position, 1.0);
    out.clip_pos = scene.view_proj * world_pos;
    out.world_pos = world_pos.xyz;
    out.world_normal = normalize((obj.normal_matrix * vec4<f32>(in.normal, 0.0)).xyz);
    out.uv = in.uv;
    return out;
}

fn encode_oct_normal(n_in: vec3<f32>) -> vec2<f32> {
    let n = n_in / max(abs(n_in.x) + abs(n_in.y) + abs(n_in.z), 1e-6);
    var xy = n.xy;
    if (n.z < 0.0) {
        let sx = select(-1.0, 1.0, xy.x >= 0.0);
        let sy = select(-1.0, 1.0, xy.y >= 0.0);
        xy = vec2<f32>((1.0 - abs(xy.y)) * sx, (1.0 - abs(xy.x)) * sy);
    }
    return xy;
}

fn sample_shadow_pcf(world_pos: vec3<f32>, world_normal: vec3<f32>) -> f32 {
    let light_dir = normalize(scene.key_light_dir.xyz);
    let ndotl = max(dot(world_normal, light_dir), 0.0);
    let slope_bias = max(scene.key_light_color.w * (1.0 - ndotl), scene.key_light_color.w * 0.25);

    let offset_pos = world_pos + world_normal * (slope_bias * 2.0);
    let light_clip = scene.light_vp * vec4<f32>(offset_pos, 1.0);
    let ndc = light_clip.xyz / max(light_clip.w, 1e-6);

    let uv = vec2<f32>(ndc.x * 0.5 + 0.5, 0.5 - ndc.y * 0.5);
    let current_depth = ndc.z - slope_bias;

    let dims = vec2<f32>(textureDimensions(shadow_map));
    let texel = 1.0 / max(dims, vec2<f32>(1.0, 1.0));
    let clamped_uv = clamp(uv, vec2<f32>(0.0), vec2<f32>(1.0));

    var sum: f32 = 0.0;
    for (var dy: i32 = -1; dy <= 1; dy = dy + 1) {
        for (var dx: i32 = -1; dx <= 1; dx = dx + 1) {
            let sample_uv = clamp(
                clamped_uv + vec2<f32>(f32(dx), f32(dy)) * texel,
                vec2<f32>(0.0),
                vec2<f32>(1.0)
            );
            sum = sum + textureSampleCompare(
                shadow_map,
                shadow_sampler,
                sample_uv,
                clamp(current_depth, 0.0, 1.0)
            );
        }
    }
    let pcf = sum / 9.0;
    let in_bounds = uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0 && ndc.z >= 0.0 && ndc.z <= 1.0;
    let enabled = scene.camera_pos.w > 0.5 && obj.bounds_params.z > 0.5;
    return select(1.0, pcf, enabled && in_bounds);
}

@fragment
fn fs_main(in: VertexOut) -> FragmentOut {
    let n = normalize(in.world_normal);
    let view_dir = normalize(scene.camera_pos.xyz - in.world_pos);
    let light_dir = normalize(scene.key_light_dir.xyz);

    let tex_sample = textureSample(albedo_tex, albedo_sampler, in.uv);
    let shadow_vis = sample_shadow_pcf(in.world_pos, n);

    var albedo = obj.base_color.rgb;
    var alpha = obj.base_color.a;
    if (obj.material_params.z > 0.5) {
        albedo = albedo * tex_sample.rgb;
        alpha = alpha * tex_sample.a;
    }
    if (alpha < 0.02) {
        discard;
    }

    let linear_depth = clamp(length(scene.camera_pos.xyz - in.world_pos) / 40.0, 0.0, 1.0);
    let gbuf = vec4<f32>(encode_oct_normal(n), linear_depth, obj.bounds_params.w);

    let style_id = i32(round(obj.material_params.x));
    var out: FragmentOut;
    out.gbuffer = gbuf;

    // Style 0: Flat
    if (style_id == 0) {
        let shadow_mix = mix(scene.shadow_tint.rgb, vec3<f32>(1.0), mix(1.0 - scene.shadow_tint.w * 0.45, 1.0, shadow_vis));
        out.color = vec4<f32>(albedo * shadow_mix, alpha);
        return out;
    }

    // Style 1: Gradient
    if (style_id == 1) {
        let min_y = obj.material_params.w;
        let max_y = max(obj.bounds_params.x, min_y + 1e-4);
        let h = clamp((in.world_pos.y - min_y) / (max_y - min_y), 0.0, 1.0);
        let grad_col = mix(obj.base_color.rgb, obj.secondary_color.rgb, h);
        let ndotl = max(dot(n, light_dir), 0.0);
        let lit = mix(0.65, 1.08, ndotl * shadow_vis);
        let shadow_factor = mix(scene.shadow_tint.rgb, vec3<f32>(1.0), mix(1.0 - scene.shadow_tint.w * 0.5, 1.0, shadow_vis));
        out.color = vec4<f32>(grad_col * lit * shadow_factor, alpha);
        return out;
    }

    // Style 2: Toon
    let steps = max(obj.material_params.y, 1.0);
    let raw_ndotl = max(dot(n, light_dir), 0.0);
    let quantized = floor(raw_ndotl * steps + 0.25) / steps;
    let stepped_shadow = step(0.45, shadow_vis);
    let lit_band = clamp(quantized * stepped_shadow, 0.0, 1.0);

    let dark_side = albedo * mix(vec3<f32>(1.0), scene.shadow_tint.rgb, scene.shadow_tint.w) * (0.45 + scene.ambient_color.w * 0.5);
    let light_side = albedo * (scene.key_light_color.rgb * scene.key_light_dir.w + scene.ambient_color.rgb * scene.ambient_color.w * 0.35);
    var color = mix(dark_side, light_side, lit_band);

    if (scene.point_light_pos.w > 0.001) {
        let to_pt = scene.point_light_pos.xyz - in.world_pos;
        let dist = length(to_pt);
        let atten = clamp(1.0 - dist / max(scene.point_light_color.w, 0.001), 0.0, 1.0);
        let pt_ndotl = max(dot(n, normalize(to_pt)), 0.0);
        let pt_band = floor(pt_ndotl * steps + 0.3) / steps;
        color = color + albedo * scene.point_light_color.rgb * (scene.point_light_pos.w * atten * atten * pt_band);
    }

    let half_vec = normalize(light_dir + view_dir);
    let ndoth = max(dot(n, half_vec), 0.0);
    let spec_mask = smoothstep(0.92, 0.96, ndoth) * stepped_shadow;
    color = color + scene.key_light_color.rgb * (spec_mask * obj.bounds_params.y * 0.35);

    let rim = pow(1.0 - max(dot(n, view_dir), 0.0), 3.0);
    let rim_mask = smoothstep(0.45, 0.65, rim) * (0.35 + 0.65 * raw_ndotl);
    color = color + obj.secondary_color.rgb * (rim_mask * obj.secondary_color.a);

    out.color = vec4<f32>(color, alpha);
    return out;
}
"""

LINE_ART_WGSL = """
struct LineArtUniforms {
    ink_color: vec4<f32>,  // linear rgb + alpha
    params: vec4<f32>,     // x = thickness_px, y = depth_thresh, z = normal_thresh, w = unused
};

@group(0) @binding(0) var<uniform> line_art: LineArtUniforms;
@group(0) @binding(1) var color_tex: texture_2d<f32>;
@group(0) @binding(2) var gbuffer_tex: texture_2d<f32>;
@group(0) @binding(3) var post_sampler: sampler;

struct FullscreenOut {
    @builtin(position) pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
};

@vertex
fn vs_fullscreen(@builtin(vertex_index) vid: u32) -> FullscreenOut {
    var positions = array<vec2<f32>, 3>(
        vec2<f32>(-1.0, -1.0),
        vec2<f32>(3.0, -1.0),
        vec2<f32>(-1.0, 3.0)
    );
    let p = positions[vid];
    var out: FullscreenOut;
    out.pos = vec4<f32>(p, 0.0, 1.0);
    out.uv = vec2<f32>(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5);
    return out;
}

@fragment
fn fs_line_art(in: FullscreenOut) -> @location(0) vec4<f32> {
    let base = textureSample(color_tex, post_sampler, in.uv);
    let dims = vec2<f32>(textureDimensions(gbuffer_tex));
    let step_uv = (line_art.params.x / max(dims, vec2<f32>(1.0, 1.0)));

    let c = textureSample(gbuffer_tex, post_sampler, in.uv);
    let n = textureSample(gbuffer_tex, post_sampler, clamp(in.uv + vec2<f32>(0.0, -step_uv.y), vec2<f32>(0.0), vec2<f32>(1.0)));
    let s = textureSample(gbuffer_tex, post_sampler, clamp(in.uv + vec2<f32>(0.0, step_uv.y), vec2<f32>(0.0), vec2<f32>(1.0)));
    let e = textureSample(gbuffer_tex, post_sampler, clamp(in.uv + vec2<f32>(step_uv.x, 0.0), vec2<f32>(0.0), vec2<f32>(1.0)));
    let w = textureSample(gbuffer_tex, post_sampler, clamp(in.uv + vec2<f32>(-step_uv.x, 0.0), vec2<f32>(0.0), vec2<f32>(1.0)));

    let has_ink_target = max(c.w, max(max(n.w, s.w), max(e.w, w.w))) > 0.001;

    // Depth discontinuity (silhouette)
    let depth_diff = max(
        max(abs(c.z - n.z), abs(c.z - s.z)),
        max(abs(c.z - e.z), abs(c.z - w.z))
    );
    let depth_edge = smoothstep(line_art.params.y * 0.5, line_art.params.y * 1.3, depth_diff);

    // Normal discontinuity (interior creases / low-poly bevel folds)
    let normal_diff = max(
        max(length(c.xy - n.xy), length(c.xy - s.xy)),
        max(length(c.xy - e.xy), length(c.xy - w.xy))
    );
    let normal_edge = smoothstep(line_art.params.z * 0.6, line_art.params.z * 1.4, normal_diff);

    // Object-ID discontinuity (crisp separation between adjacent shapes & background)
    let id_diff = max(
        max(abs(c.w - n.w), abs(c.w - s.w)),
        max(abs(c.w - e.w), abs(c.w - w.w))
    );
    let id_edge = smoothstep(0.002, 0.015, id_diff);

    let raw_edge = max(id_edge, max(depth_edge, normal_edge * 0.85));
    let edge = select(0.0, raw_edge, has_ink_target) * line_art.ink_color.a;

    let out_rgb = mix(base.rgb, line_art.ink_color.rgb, edge);
    let out_a = max(base.a, edge);
    return vec4<f32>(out_rgb, out_a);
}
"""
