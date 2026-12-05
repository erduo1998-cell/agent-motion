#[path = "../../ff-tracking/tools/backend.rs"]
mod backend;

use fframes::media::ImageData;
use fframes::{
    AudioMap, Color, Duration, EncoderOptions, FFramesContext, Frame, FrameRenderer, RenderOptions, Shader,
    ShaderUniforms, Svgr, Video, svgr, usvgr,
};
use fframes_skia_renderer::{SkiaCpuCtx, SkiaFrameRenderer};
use serde::Deserialize;
use std::collections::HashMap;
use std::error::Error;
use std::path::{Path, PathBuf};
use std::process::{ExitCode, Stdio};
use std::sync::Mutex;

const WIDTH: usize = 1920;
const HEIGHT: usize = 1080;
const FPS: usize = 30;
type Result<T> = std::result::Result<T, Box<dyn Error>>;

#[derive(Deserialize)]
struct Plan {
    sources: Vec<PathBuf>,
    fonts: Vec<PathBuf>,
    frames: Vec<Scene>,
}

#[derive(Deserialize)]
struct Scene {
    camera: Camera,
    layers: Vec<Layer>,
}

#[derive(Deserialize)]
#[serde(default)]
struct Camera {
    pan: [f32; 2],
    zoom: f32,
    roll: f32,
    tilt: [f32; 2],
    focus: f32,
    dof: f32,
}

impl Default for Camera {
    fn default() -> Self {
        Self {
            pan: [0.0; 2],
            zoom: 1.0,
            roll: 0.0,
            tilt: [0.0; 2],
            focus: 0.0,
            dof: 0.0,
        }
    }
}

#[derive(Deserialize)]
struct Layer {
    source: usize,
    #[serde(default)]
    position: [f32; 2],
    #[serde(default = "unit_scale")]
    scale: [f32; 2],
    #[serde(default)]
    rotation: f32,
    #[serde(default)]
    depth: f32,
    #[serde(default = "one")]
    opacity: f32,
    #[serde(default)]
    blur: f32,
    #[serde(default = "one")]
    brightness: f32,
    #[serde(default)]
    grayscale: f32,
    #[serde(default)]
    space: String,
    #[serde(default)]
    blend: String,
    #[serde(default)]
    fit: String,
    #[serde(rename = "box", default = "canvas_box")]
    bounds: [f32; 4],
    #[serde(default = "canvas_box")]
    clip: [f32; 4],
}

fn one() -> f32 {
    1.0
}
fn unit_scale() -> [f32; 2] {
    [1.0; 2]
}
fn canvas_box() -> [f32; 4] {
    [0.0, 0.0, WIDTH as f32, HEIGHT as f32]
}

fn flatten(plan: &Plan, directory: &Path) -> Result<()> {
    let mut fonts = usvgr::fontdb::Database::new();
    fonts.load_system_fonts();
    for path in &plan.fonts {
        fonts.load_font_file(path)?;
    }

    let raster = SkiaCpuCtx::new(WIDTH, HEIGHT);
    let mut renderer = SkiaFrameRenderer::new(&raster);
    for (index, source) in plan.sources.iter().enumerate() {
        if source.extension().and_then(|v| v.to_str()) != Some("svg") {
            continue;
        }

        let options = usvgr::Options {
            resources_dir: source.parent().map(Path::to_owned),
            ..Default::default()
        };
        let svg = std::fs::read_to_string(source)?;
        let tree = usvgr::Tree::from_str(&svg, &options, &fonts)
            .map_err(|error| format!("{}: {error}", source.display()))?;
        let plane = renderer.render_tree(&tree, Color::TRANSPARENT, WIDTH as u32, HEIGHT as u32)?;
        let destination = directory.join(format!("plane-{index:06}.png"));
        plane.save_png(&destination)?;
    }
    Ok(())
}

struct Lens {
    plan: Plan,
    sources: Vec<PathBuf>,
    images: Mutex<HashMap<usize, ImageData<'static>>>,
    reusable: Vec<bool>,
    shader: Shader,
}

impl Lens {
    fn new(plan: Plan, sources: Vec<PathBuf>) -> Self {
        let mut use_count = vec![0; sources.len()];
        for scene in &plan.frames {
            for layer in &scene.layers {
                use_count[layer.source] += 1;
            }
        }
        Self {
            plan,
            sources,
            images: Mutex::new(HashMap::new()),
            reusable: use_count.into_iter().map(|count| count >= 6).collect(),
            shader: Shader::sksl(include_str!("../shaders/plane.sksl")),
        }
    }

    fn plane(&self, index: usize) -> ImageData<'static> {
        if self.reusable[index] {
            if let Some(cached) = self.images.lock().unwrap().get(&index) {
                return cached.clone();
            }
        }
        let path = &self.sources[index];
        let name = path.to_string_lossy();
        let bytes = std::fs::read(path).unwrap_or_else(|err| panic!("reading {name}: {err}"));
        let data = ImageData::new_from_bytes(&name, &bytes)
            .unwrap_or_else(|err| panic!("decoding {name}: {err:?}"));
        let created = ImageData::new_from_raw_data(data.href(), name.into_owned(), data.metadata);
        if self.reusable[index] {
            let mut cache = self.images.lock().unwrap();
            // Repeated decor usually fits in this cache. Decoded video frames do not enter it.
            if cache.len() < 24 {
                cache.insert(index, created.clone());
            }
        }
        created
    }

    fn layer<'a>(&self, frame: &Frame, layer: &'a Layer, camera: &Camera) -> Svgr<'a> {
        let still = Camera::default();
        let camera = if layer.space == "screen" { &still } else { camera };
        let image = self.plane(layer.source);
        let size = [image.metadata.width as f32, image.metadata.height as f32];
        let [mut x, mut y, mut width, mut height] = layer.bounds;
        if layer.fit != "stretch" && !layer.fit.is_empty() {
            let scale_x = width / size[0];
            let scale_y = height / size[1];
            let fit = if layer.fit == "cover" {
                scale_x.max(scale_y)
            } else {
                scale_x.min(scale_y)
            };
            x += (width - size[0] * fit) / 2.0;
            y += (height - size[1] * fit) / 2.0;
            width = size[0] * fit;
            height = size[1] * fit;
        }
        let [cx, cy, cw, ch] = layer.clip;
        let [bx, by, bw, bh] = layer.bounds;
        let [dx, dy] = camera.pan;
        let [pitch, yaw] = camera.tilt;
        let [px, py] = layer.position;
        let [sx, sy] = layer.scale;
        let blur = layer.blur + (camera.focus - layer.depth).abs() * camera.dof;
        let uniforms = ShaderUniforms::new()
            .image("source", &image)
            .float2("imageSize", size[0], size[1])
            .float4("imageBox", x, y, width, height)
            .float4("clipBox", cx, cy, cw, ch)
            .float4("sourceCrop", bx, by, bw, bh)
            .float("useSourceCrop", if layer.fit == "cover" { 1.0 } else { 0.0 })
            .float2("position", px, py)
            .float2("scale", sx, sy)
            .float2("pan", dx, dy)
            .float2("tilt", yaw.to_radians().sin(), pitch.to_radians().sin())
            .float("rotation", layer.rotation.to_radians())
            .float("roll", camera.roll.to_radians())
            .float("depth", layer.depth)
            .float("zoom", camera.zoom)
            .float("blur", blur)
            .float("opacity", layer.opacity)
            .float("brightness", layer.brightness)
            .float("grayscale", layer.grayscale);
        let projected = self.shader.draw(frame, uniforms);
        let blend = if layer.blend.is_empty() { "normal" } else { &layer.blend };
        svgr!(<g mix-blend-mode={blend}>
            <image href={projected.href()} x="0" y="0" width={WIDTH} height={HEIGHT} />
        </g>)
    }
}

impl Video for Lens {
    const FPS: usize = FPS;
    const WIDTH: usize = WIDTH;
    const HEIGHT: usize = HEIGHT;
    const BACKGROUND_COLOR: Color = Color::BLACK;

    fn audio(&self) -> AudioMap<'_> {
        AudioMap::none()
    }

    fn duration(&self) -> Duration<'_> {
        Duration::Frames(self.plan.frames.len())
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let scene = &self.plan.frames[frame.index];
        let layers = scene
            .layers
            .iter()
            .filter(|layer| layer.opacity > 0.0)
            .map(|layer| self.layer(&frame, layer, &scene.camera))
            .collect::<Vec<_>>();
        svgr!(<svg xmlns="http://www.w3.org/2000/svg" width={WIDTH} height={HEIGHT}>{layers}</svg>)
    }
}

fn render(plan_file: &Path, work: &Path, output: &str) -> Result<ExitCode> {
    let plan: Plan = serde_json::from_reader(std::fs::File::open(plan_file)?)?;
    eprintln!("flat: {} independent used sources", plan.sources.len());
    flatten(&plan, work)?;
    let shader = Shader::sksl(include_str!("../shaders/plane.sksl"));
    fframes_skia_renderer::render::compile_shader(&shader)
        .map_err(|err| format!("layer SkSL: {err:?}"))?;
    eprintln!("lens: {} frames at {WIDTH}×{HEIGHT}/{FPS}", plan.frames.len());

    // The same upstream CLI drives preview, render and encoder setup. Start a new
    // process to provide its expected CLI arguments after consuming our own.
    if std::env::var_os("MOTION_LENS_PLAN").is_none() {
        let status = std::process::Command::new(std::env::current_exe()?)
            .env("MOTION_LENS_PLAN", plan_file)
            .env("MOTION_LENS_WORK", work)
            .arg("render")
            .arg("--output")
            .arg(output)
            .stdin(Stdio::null())
            .status()?;
        return Ok(if status.success() { ExitCode::SUCCESS } else { ExitCode::FAILURE });
    }
    unreachable!()
}

fn lens_main(plan_file: &Path, work: &Path) -> Result<ExitCode> {
    let plan: Plan = serde_json::from_reader(std::fs::File::open(plan_file)?)?;
    let planes = plan.sources.iter().enumerate().map(|(index, source)| {
        if source.extension().and_then(|v| v.to_str()) == Some("svg") {
            work.join(format!("plane-{index:06}.png"))
        } else {
            source.clone()
        }
    }).collect();
    let lens = Lens::new(plan, planes);
    Ok(backend::run(
        &lens,
        RenderOptions {
            video_encoder_options: EncoderOptions {
                preferred_encoder: Some("libx264"),
                codec_params: Some(&[("crf", "15"), ("preset", "fast")]),
                ..Default::default()
            },
            ..Default::default()
        },
        "motion.mp4",
        true,
    ))
}

fn run() -> Result<ExitCode> {
    if let Some(plan) = std::env::var_os("MOTION_LENS_PLAN") {
        let work = std::env::var_os("MOTION_LENS_WORK").ok_or("missing MOTION_LENS_WORK")?;
        return lens_main(Path::new(&plan), Path::new(&work));
    }
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: evelyn-motion PLAN WORK OUTPUT".into());
    }
    render(Path::new(&args[1]), Path::new(&args[2]), &args[3])
}

fn main() -> ExitCode {
    match run() {
        Ok(code) => code,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}
