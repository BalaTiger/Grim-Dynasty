// Terrain shader pair for the D3D11 renderer.
//
// The uniforms here are not invented. They are the names recovered from the shipped
// terrain shader's constant list, mapped onto the ones that a flat untextured-to-bump
// ground actually consumes:
//
//   objectToWorldMatrix  -> world
//   objectToScreenMatrix -> worldViewProjection
//   normalMatrix         -> normal transform
//   cameraOrigin         -> camera position, used for the distance term
//   groundAmbientColor   -> ambient, from below
//   skyAmbientColor      -> ambient, from above
//   lightColor           -> directional light colour
//   lightPosition        -> directional light direction, normalised
//   diffuseColor         -> tint multiplied into the base sample
//   baseSampler          -> the diffuse texture, rock_slateMossy01A_dif.tex
//
// What is NOT faithful and is labelled as such: this version has no bumpSampler, no
// opacitySampler and no shadowSampler0..3. Those belong to the full terrain shader and
// need the terrain layer maps and shadow cascades, which are separate work. The lighting
// here is a two-term ambient plus one directional lobe, which is the shape the recovered
// constants imply but not the exact expression the shipped shader evaluates.

cbuffer TerrainConstants : register(b0)
{
    float4x4 world;                 // objectToWorldMatrix
    float4x4 worldViewProjection;   // objectToScreenMatrix
    float4x4 normalMatrix;          // normal transform
    float4   cameraOrigin;          // xyz camera position, w unused
    float4   lightPosition;         // xyz direction to the light, w unused
    float4   lightColor;            // rgb light colour, a intensity
    float4   groundAmbientColor;    // rgb, wax
    float4   skyAmbientColor;       // rgb, wax
    float4   diffuseColor;          // rgb tint, a unused
    float4   fogParams;             // x near, y far, z strength, w unused
};

Texture2D    baseSampler   : register(t0);
SamplerState baseSamplerState : register(s0);

struct VSIn
{
    float3 position : POSITION;
    float3 normal   : NORMAL;
    float2 uv       : TEXCOORD0;
};

struct VSOut
{
    float4 position : SV_POSITION;
    float3 worldPos : TEXCOORD0;
    float3 normal   : TEXCOORD1;
    float2 uv       : TEXCOORD2;
};

VSOut VSMain(VSIn input)
{
    VSOut o;
    float4 worldPos = mul(float4(input.position, 1.0), world);
    o.worldPos = worldPos.xyz;
    o.position = mul(float4(input.position, 1.0), worldViewProjection);
    o.normal = normalize(mul(float4(input.normal, 0.0), normalMatrix).xyz);
    o.uv = input.uv;
    return o;
}

float4 PSMain(VSOut input) : SV_TARGET
{
    float4 albedo = baseSampler.Sample(baseSamplerState, input.uv);
    albedo.rgb *= diffuseColor.rgb;

    float3 n = normalize(input.normal);
    float3 l = normalize(lightPosition.xyz);

    // Hemispheric ambient: the ground gets skyAmbientColor from above and
    // groundAmbientColor from below, which is what the two recovered constants are for.
    float up = saturate(n.y * 0.5 + 0.5);
    float3 ambient = lerp(groundAmbientColor.rgb, skyAmbientColor.rgb, up);

    // One directional lobe. Wrapped diffuse rather than clamped, so a flat floor facing
    // straight up still varies slightly with the light direction instead of going
    // uniformly bright.
    float ndl = dot(n, l);
    float wrapped = saturate((ndl + 0.35) / 1.35);
    float3 direct = lightColor.rgb * (lightColor.a * wrapped);

    float3 colour = albedo.rgb * (ambient + direct);

    // Distance fade toward the far plane, standing in for the shipped fog.
    float dist = length(input.worldPos - cameraOrigin.xyz);
    float fog = saturate((dist - fogParams.x) / max(1e-3, fogParams.y - fogParams.x));
    colour = lerp(colour, groundAmbientColor.rgb * 0.5, fog * fogParams.z);

    return float4(colour, 1.0);
}
