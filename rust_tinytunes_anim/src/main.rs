use fontdue::{Font, FontSettings};
use rayon::prelude::*;
use std::env;
use std::fs;
use std::io::{self, BufWriter, Write};

const W: usize = 1080;
const H: usize = 1920;
const FPS: f32 = 60.0;

#[inline]
fn clamp01(x: f32) -> f32 {
    if x < 0.0 { 0.0 } else if x > 1.0 { 1.0 } else { x }
}

#[inline]
fn smoothstep(e0: f32, e1: f32, x: f32) -> f32 {
    let t = clamp01((x - e0) / (e1 - e0));
    t * t * (3.0 - 2.0 * t)
}

#[inline]
fn lerp_rgb(a: [f32; 3], b: [f32; 3], t: f32) -> [f32; 3] {
    [
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    ]
}

#[inline]
fn blend_rgba(dst: &mut [u8], r: f32, g: f32, b: f32, a: f32) {
    let a = clamp01(a);
    let inv = 1.0 - a;
    dst[0] = (dst[0] as f32 * inv + r * a).clamp(0.0, 255.0) as u8;
    dst[1] = (dst[1] as f32 * inv + g * a).clamp(0.0, 255.0) as u8;
    dst[2] = (dst[2] as f32 * inv + b * a).clamp(0.0, 255.0) as u8;
}

fn draw_text_centered(
    buf: &mut [u8],
    font: &Font,
    text: &str,
    size: f32,
    cx: f32,
    cy: f32,
    fill: [f32; 3],
    outline: [f32; 3],
) {
    let mut glyphs = Vec::new();
    let mut total_w = 0.0f32;
    for ch in text.chars() {
        let (metrics, bitmap) = font.rasterize(ch, size);
        total_w += metrics.advance_width;
        glyphs.push((metrics, bitmap));
    }
    let mut pen_x = cx - total_w * 0.5;
    let base_y = cy + size * 0.34;

    // Soft dark drop-outline pass + bright fill pass
    for (pass, col) in [(0, outline), (1, fill)] {
        let mut px_cur = pen_x;
        let offsets: &[(i32, i32)] = if pass == 0 {
            &[(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2), (0, 5)]
        } else {
            &[(0, 0)]
        };
        for (metrics, bitmap) in &glyphs {
            let gx = px_cur.round() as i32 + metrics.xmin;
            let gy = base_y.round() as i32 - metrics.height as i32 - metrics.ymin;
            for &(ox, oy) in offsets {
                for row in 0..metrics.height {
                    let yy = gy + row as i32 + oy;
                    if yy < 0 || yy >= H as i32 { continue; }
                    for col_x in 0..metrics.width {
                        let xx = gx + col_x as i32 + ox;
                        if xx < 0 || xx >= W as i32 { continue; }
                        let cov = bitmap[row * metrics.width + col_x] as f32 / 255.0;
                        if cov > 0.01 {
                            let idx = (yy as usize * W + xx as usize) * 3;
                            blend_rgba(&mut buf[idx..idx + 3], col[0], col[1], col[2], cov);
                        }
                    }
                }
            }
            px_cur += metrics.advance_width;
        }
        let _ = &mut pen_x;
    }
}

fn draw_glossy_sphere(buf: &mut [u8], cx: f32, cy: f32, r: f32, base: [f32; 3]) {
    if r < 2.0 { return; }
    let x0 = ((cx - r - 12.0).max(0.0)) as usize;
    let x1 = ((cx + r + 14.0).min((W - 1) as f32)) as usize;
    let y0 = ((cy - r - 12.0).max(0.0)) as usize;
    let y1 = ((cy + r + 18.0).min((H - 1) as f32)) as usize;

    let lx = -0.48f32;
    let ly = -0.55f32;
    let lz = 0.68f32;

    for y in y0..=y1 {
        for x in x0..=x1 {
            let idx = (y * W + x) * 3;
            // Soft ground shadow
            let sdx = (x as f32 - (cx + 6.0)) / (r * 1.05);
            let sdy = (y as f32 - (cy + 12.0)) / (r * 1.05);
            let sd = (sdx * sdx + sdy * sdy).sqrt();
            if sd < 1.0 {
                let sa = (1.0 - sd) * 0.25;
                blend_rgba(&mut buf[idx..idx + 3], 20.0, 30.0, 60.0, sa);
            }

            let dx = x as f32 - cx;
            let dy = y as f32 - cy;
            let d2 = dx * dx + dy * dy;
            if d2 <= (r + 2.0) * (r + 2.0) {
                let dist = d2.sqrt();
                let aa = clamp01(r + 1.0 - dist);
                if aa > 0.01 {
                    let nz = ((r * r - d2).max(0.0)).sqrt() / r;
                    let nx = dx / r;
                    let ny = dy / r;
                    let diff = (nx * lx + ny * ly + nz * lz).max(0.0);
                    let rz = 2.0 * diff * nz - lz;
                    let spec = rz.max(0.0).powi(24);
                    let rim = (1.0 - nz).powf(2.2) * 0.45;
                    let mut col = [
                        base[0] * (0.45 + 0.55 * diff) + 255.0 * (spec * 0.85 + rim * 0.35),
                        base[1] * (0.45 + 0.55 * diff) + 255.0 * (spec * 0.85 + rim * 0.35),
                        base[2] * (0.45 + 0.55 * diff) + 255.0 * (spec * 0.85 + rim * 0.35),
                    ];
                    if dist > r - 5.0 {
                        let ring = smoothstep(r - 5.0, r - 2.0, dist);
                        col = lerp_rgb(col, [255.0, 255.0, 255.0], ring * 0.85);
                    }
                    blend_rgba(&mut buf[idx..idx + 3], col[0], col[1], col[2], aa);
                }
            }
        }
    }
}

fn draw_cloud(buf: &mut [u8], cx: f32, cy: f32, sc: f32) {
    let puffs = [
        (-48.0 * sc, 8.0 * sc, 36.0 * sc),
        (-16.0 * sc, -12.0 * sc, 46.0 * sc),
        (24.0 * sc, -8.0 * sc, 42.0 * sc),
        (54.0 * sc, 10.0 * sc, 32.0 * sc),
    ];
    for &(ox, oy, rr) in &puffs {
        let px = cx + ox;
        let py = cy + oy;
        let x0 = ((px - rr - 2.0).max(0.0)) as usize;
        let x1 = ((px + rr + 2.0).min((W - 1) as f32)) as usize;
        let y0 = ((py - rr - 2.0).max(0.0)) as usize;
        let y1 = ((py + rr + 2.0).min((H - 1) as f32)) as usize;
        for y in y0..=y1 {
            for x in x0..=x1 {
                let d = ((x as f32 - px).powi(2) + (y as f32 - py).powi(2)).sqrt();
                let a = clamp01(rr + 1.0 - d) * 0.92;
                if a > 0.01 {
                    let idx = (y * W + x) * 3;
                    blend_rgba(&mut buf[idx..idx + 3], 255.0, 255.0, 255.0, a);
                }
            }
        }
    }
}

fn render_frame(f: usize, total_frames: usize, font_head: &Font, font_sub: &Font) -> Vec<u8> {
    let t = f as f32 / FPS;
    let dur = total_frames as f32 / FPS;
    let mut buf = vec![0u8; W * H * 3];

    let rainbow_cols: [[f32; 3]; 5] = [
        [239.0, 68.0, 68.0],   // 1 Red
        [245.0, 158.0, 11.0],  // 2 Orange/Gold
        [234.0, 179.0, 8.0],   // 3 Sunny Yellow
        [16.0, 185.0, 129.0],  // 4 Emerald Green
        [59.0, 130.0, 246.0],  // 5 Sky Blue
    ];

    // Parallel per-row sky + rainbow + sun + rolling hills shader
    let sun_x = 850.0 + 26.0 * (t * 0.7).sin();
    let sun_y = 430.0 + 14.0 * (t * 1.1).cos();
    let rb_cx = 540.0f32;
    let rb_cy = 960.0f32;
    let rb_prog = smoothstep(0.4, 2.8, t);

    buf.par_chunks_mut(W * 3).enumerate().for_each(|(y, row)| {
        let yf = y as f32;
        let u = yf / H as f32;
        let sky = lerp_rgb([125.0, 211.0, 252.0], [224.0, 242.0, 254.0], u);

        // Rolling 2.5D parallax hills
        let h1 = 1460.0 + 48.0 * ((0.0045 * 0.0) + t * 0.8).sin();
        let _ = h1;

        for x in 0..W {
            let xf = x as f32;
            let mut col = sky;

            // Twinkling sparkle stars in upper sky
            let hash = ((x * 73856093) ^ (y * 19349663)) & 4095;
            if y < 650 && hash == 7 {
                let tw = 0.5 + 0.5 * (t * 4.0 + xf * 0.1).sin();
                col = lerp_rgb(col, [255.0, 255.0, 240.0], tw * 0.7);
            }

            // Glowing Sun
            let sd = ((xf - sun_x).powi(2) + (yf - sun_y).powi(2)).sqrt();
            if sd < 155.0 {
                let glow = clamp01(1.0 - sd / 155.0).powi(2) * 0.55;
                col = lerp_rgb(col, [254.0, 240.0, 138.0], glow);
            }
            if sd < 82.0 {
                let aa = clamp01(82.0 - sd);
                col = lerp_rgb(col, [253.0, 224.0, 71.0], aa);
            }

            // Animated 5-band Rainbow Arc
            if yf < rb_cy {
                let dx = xf - rb_cx;
                let dy = yf - rb_cy;
                let rd = (dx * dx + dy * dy).sqrt();
                let ang = (-dy).atan2(-dx) / std::f32::consts::PI; // 0 (left) -> 1 (right)
                if ang <= rb_prog {
                    let r_outer = 470.0 + 8.0 * (t * 2.0).sin();
                    let band_w = 24.0;
                    for (bi, &bcol) in rainbow_cols.iter().enumerate() {
                        let r0 = r_outer - (bi as f32 + 1.0) * band_w;
                        let r1 = r_outer - (bi as f32) * band_w;
                        if rd >= r0 - 1.5 && rd <= r1 + 1.5 {
                            let edge = clamp01((rd - r0 + 1.0).min(r1 + 1.0 - rd));
                            col = lerp_rgb(col, bcol, edge * 0.88);
                        }
                    }
                }
            }

            // Layered Rolling Green Hills
            let hill_far = 1450.0 + 44.0 * (xf * 0.005 + t * 0.35).sin();
            if yf >= hill_far {
                let aa = clamp01(yf - hill_far + 1.0);
                col = lerp_rgb(col, [74.0, 222.0, 128.0], aa);
            }
            let hill_near = 1560.0 + 38.0 * (xf * 0.007 - t * 0.55).cos();
            if yf >= hill_near {
                let aa = clamp01(yf - hill_near + 1.0);
                col = lerp_rgb(col, [34.0, 197.0, 94.0], aa);
            }

            let idx = x * 3;
            row[idx] = col[0].clamp(0.0, 255.0) as u8;
            row[idx + 1] = col[1].clamp(0.0, 255.0) as u8;
            row[idx + 2] = col[2].clamp(0.0, 255.0) as u8;
        }
    });

    // Drifting fluffy clouds
    let c1_x = ((t * 42.0) % 1360.0) - 140.0;
    let c2_x = ((t * 28.0 + 620.0) % 1360.0) - 140.0;
    draw_cloud(&mut buf, c1_x, 340.0, 1.15);
    draw_cloud(&mut buf, c2_x, 510.0, 0.90);

    // Top Title
    draw_text_centered(
        &mut buf, font_head, "RAINBOW COUNT 1 TO 5!", 86.0,
        540.0, 190.0, [255.0, 255.0, 255.0], [30.0, 41.0, 59.0],
    );

    // 5 Glossy 3D Rainbow Number Orbs popping in 1-by-1
    let count_start = 2.8f32;
    let count_step = (dur - 4.8) / 5.0;
    let orb_positions = [
        (230.0, 1060.0),
        (540.0, 1010.0),
        (850.0, 1060.0),
        (370.0, 1280.0),
        (710.0, 1280.0),
    ];

    let mut active_num = 0usize;
    for i in 0..5 {
        let t_pop = count_start + i as f32 * count_step;
        if t >= t_pop {
            active_num = i + 1;
            let u = clamp01((t - t_pop) / 0.35);
            let spring = u + (u * std::f32::consts::PI).sin() * 0.24;
            let bob = 10.0 * (t * 3.4 + i as f32 * 0.9).sin();
            let (ox, oy) = orb_positions[i];
            draw_glossy_sphere(&mut buf, ox, oy + bob, 96.0 * spring, rainbow_cols[i]);
            let label = (i + 1).to_string();
            draw_text_centered(
                &mut buf, font_head, &label, 110.0 * spring,
                ox, oy + bob, [255.0, 255.0, 255.0], [20.0, 30.0, 50.0],
            );
        }
    }

    // Bottom Cheerful Status Text
    let bot_msg = if active_num == 0 {
        "LET'S COUNT THE RAINBOW!".to_string()
    } else {
        format!("COUNT: {} / 5 COLORS!", active_num)
    };
    draw_text_centered(
        &mut buf, font_sub, &bot_msg, 52.0,
        540.0, 1690.0, [255.0, 255.0, 255.0], [20.0, 83.0, 45.0],
    );

    buf
}

fn draw_rounded_box(buf: &mut [u8], x0: f32, y0: f32, x1: f32, y1: f32, r: f32, fill: [f32; 3], alpha: f32) {
    let ix0 = (x0.max(0.0)) as usize;
    let ix1 = (x1.min((W - 1) as f32)) as usize;
    let iy0 = (y0.max(0.0)) as usize;
    let iy1 = (y1.min((H - 1) as f32)) as usize;
    for y in iy0..=iy1 {
        let yf = y as f32;
        for x in ix0..=ix1 {
            let xf = x as f32;
            let cx = xf.clamp(x0 + r, x1 - r);
            let cy = yf.clamp(y0 + r, y1 - r);
            let d = ((xf - cx).powi(2) + (yf - cy).powi(2)).sqrt();
            let aa = clamp01(r + 1.0 - d) * alpha;
            if aa > 0.01 {
                let idx = (y * W + x) * 3;
                blend_rgba(&mut buf[idx..idx + 3], fill[0], fill[1], fill[2], aa);
            }
        }
    }
}

fn draw_character(buf: &mut [u8], cx: f32, cy: f32, scale: f32, shirt: [f32; 3], hair: [f32; 3], mouth_open: f32) {
    // Body / shirt (3D glossy rounded torso)
    draw_glossy_sphere(buf, cx, cy + 95.0 * scale, 88.0 * scale, shirt);
    // Head (warm peach 3D sphere)
    draw_glossy_sphere(buf, cx, cy - 25.0 * scale, 78.0 * scale, [255.0, 214.0, 178.0]);
    // Hair cap
    draw_glossy_sphere(buf, cx, cy - 68.0 * scale, 62.0 * scale, hair);
    // Re-draw lower face so hair sits on top
    draw_glossy_sphere(buf, cx, cy - 18.0 * scale, 68.0 * scale, [255.0, 214.0, 178.0]);
    // Eyes
    draw_glossy_sphere(buf, cx - 24.0 * scale, cy - 26.0 * scale, 11.0 * scale, [30.0, 41.0, 59.0]);
    draw_glossy_sphere(buf, cx + 24.0 * scale, cy - 26.0 * scale, 11.0 * scale, [30.0, 41.0, 59.0]);
    // Rosy cheeks
    draw_glossy_sphere(buf, cx - 40.0 * scale, cy - 4.0 * scale, 12.0 * scale, [251.0, 113.0, 133.0]);
    draw_glossy_sphere(buf, cx + 40.0 * scale, cy - 4.0 * scale, 12.0 * scale, [251.0, 113.0, 133.0]);
    // Mouth (opens wide on "HA HA HA!")
    let mr = (10.0 + 16.0 * mouth_open) * scale;
    draw_glossy_sphere(buf, cx, cy + 16.0 * scale, mr, [220.0, 38.0, 75.0]);
}

fn render_johny_frame(f: usize, total_frames: usize, font_head: &Font, font_sub: &Font) -> Vec<u8> {
    let t = f as f32 / FPS;
    let dur = total_frames as f32 / FPS;
    let mut buf = vec![0u8; W * H * 3];

    // Warm cozy kitchen + sunny window background
    buf.par_chunks_mut(W * 3).enumerate().for_each(|(y, row)| {
        let yf = y as f32;
        let wall = lerp_rgb([254.0, 243.0, 199.0], [253.0, 230.0, 138.0], yf / H as f32);
        for x in 0..W {
            let xf = x as f32;
            let mut col = wall;
            // Sunny window in center-top
            if xf >= 270.0 && xf <= 810.0 && yf >= 360.0 && yf <= 840.0 {
                let sky = lerp_rgb([125.0, 211.0, 252.0], [224.0, 242.0, 254.0], (yf - 360.0) / 480.0);
                col = sky;
                if (xf - 540.0).abs() < 8.0 || (yf - 600.0).abs() < 8.0 {
                    col = [255.0, 255.0, 255.0];
                }
            }
            // Kitchen wooden counter at bottom
            if yf >= 1320.0 {
                col = lerp_rgb([180.0, 108.0, 62.0], [146.0, 82.0, 44.0], (yf - 1320.0) / (H as f32 - 1320.0));
            }
            let idx = x * 3;
            row[idx] = col[0] as u8;
            row[idx + 1] = col[1] as u8;
            row[idx + 2] = col[2] as u8;
        }
    });

    // Window frame border
    draw_rounded_box(&mut buf, 260.0, 350.0, 820.0, 368.0, 8.0, [255.0, 255.0, 255.0], 1.0);
    draw_rounded_box(&mut buf, 260.0, 832.0, 820.0, 850.0, 8.0, [255.0, 255.0, 255.0], 1.0);

    // Determine active verse (4 beats across dur)
    let u_t = t / dur;
    let (top_line, bot_line, papa_talk, johny_talk, open_mouth) = if u_t < 0.25 {
        ("JOHNY, JOHNY!", "YES, PAPA!", true, u_t > 0.12, 0.2)
    } else if u_t < 0.50 {
        ("EATING SUGAR?", "NO, PAPA!", true, u_t > 0.37, 0.1)
    } else if u_t < 0.75 {
        ("TELLING LIES?", "NO, PAPA!", true, u_t > 0.62, 0.1)
    } else {
        ("OPEN YOUR MOUTH!", "HA! HA! HA!", false, true, 1.0)
    };

    let papa_bob = if papa_talk { 14.0 * (t * 8.0).sin().abs() } else { 5.0 * (t * 2.5).sin() };
    let johny_bob = if johny_talk { 18.0 * (t * 9.0).sin().abs() } else { 6.0 * (t * 3.0).cos() };

    // Papa (left) & Johny (right, smaller)
    draw_character(&mut buf, 270.0, 1130.0 - papa_bob, 1.25, [59.0, 130.0, 246.0], [75.0, 55.0, 42.0], if papa_talk { 0.45 } else { 0.05 });
    draw_character(&mut buf, 800.0, 1190.0 - johny_bob, 0.95, [239.0, 68.0, 68.0], [120.0, 75.0, 45.0], open_mouth);

    // Sugar Jar in center on the counter
    draw_rounded_box(&mut buf, 480.0, 1160.0, 600.0, 1315.0, 22.0, [224.0, 242.0, 254.0], 0.88);
    draw_rounded_box(&mut buf, 472.0, 1138.0, 608.0, 1168.0, 10.0, [236.0, 72.0, 153.0], 1.0);
    draw_glossy_sphere(&mut buf, 520.0, 1255.0, 22.0, [255.0, 255.0, 255.0]);
    draw_glossy_sphere(&mut buf, 560.0, 1255.0, 22.0, [251.0, 191.0, 36.0]);
    draw_glossy_sphere(&mut buf, 540.0, 1220.0, 22.0, [52.0, 211.0, 153.0]);

    // Top Header Banner + Verse Text
    draw_rounded_box(&mut buf, 90.0, 120.0, 990.0, 250.0, 32.0, [255.0, 255.0, 255.0], 0.94);
    draw_text_centered(&mut buf, font_head, top_line, 84.0, 540.0, 185.0, [239.0, 68.0, 68.0], [30.0, 41.0, 59.0]);

    // Bottom Reply Banner
    draw_rounded_box(&mut buf, 120.0, 1550.0, 960.0, 1690.0, 34.0, [16.0, 185.0, 129.0], 0.95);
    draw_text_centered(&mut buf, font_head, bot_line, 80.0, 540.0, 1620.0, [255.0, 255.0, 255.0], [20.0, 83.0, 45.0]);
    draw_text_centered(&mut buf, font_sub, "TINY TUNES WORLD", 34.0, 540.0, 1755.0, [255.0, 255.0, 255.0], [30.0, 41.0, 59.0]);

    buf
}

fn main() -> io::Result<()> {
    let args: Vec<String> = env::args().collect();
    let total_frames: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(900);
    let mode = args.get(2).map(|s| s.as_str()).unwrap_or("rainbow");

    let head_bytes = fs::read(r"C:\Windows\Fonts\impact.ttf").expect("impact.ttf");
    let sub_bytes = fs::read(r"C:\Windows\Fonts\segoeuib.ttf").expect("segoeuib.ttf");
    let font_head = Font::from_bytes(head_bytes, FontSettings::default()).unwrap();
    let font_sub = Font::from_bytes(sub_bytes, FontSettings::default()).unwrap();

    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(W * H * 3 * 4, stdout.lock());

    let chunk = 16;
    let mut start = 0;
    while start < total_frames {
        let end = (start + chunk).min(total_frames);
        let frames: Vec<Vec<u8>> = (start..end)
            .into_par_iter()
            .map(|f| {
                if mode == "johny" {
                    render_johny_frame(f, total_frames, &font_head, &font_sub)
                } else {
                    render_frame(f, total_frames, &font_head, &font_sub)
                }
            })
            .collect();
        for fb in frames {
            out.write_all(&fb)?;
        }
        start = end;
    }
    out.flush()?;
    Ok(())
}
