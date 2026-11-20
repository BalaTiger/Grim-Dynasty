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
// RECOVERED: shadowIntensity. AmbianceManager::GetShadowIntensity 0x180032cc0 returns a
// single float at +0xcc, shared by every environment, and the shipped terrain shader consumes
// it as a shadow scalar. It is applied here by attenuating the directional term, which is what
// a shadow does: it removes direct light and leaves the ambient. This demo casts no shadow
// maps, so the value scales the direct lobe uniformly rather than varying per texel.
//
// RECOVERED: bumpSampler. The shipped art pairs every _dif texture with an _nml, and the
// ground's pair is rock_slateMossy01A_dif.tex and rock_slateMossy01A_nml.tex. Both were pulled
// out of resources\Level Art.arc: the normal map is 2048x2048 DXT5, and its blue channel
// averages 229 against 37 for the diffuse, which is what a tangent space normal map looks like.
// The normal is decoded and rotated into world space, so the ground now shades as a rough
// surface rather than a flat plane.
//
// What is NOT faithful and is labelled as such: no opacitySampler and no shadowSampler0..3.
// The shadow cascades are absent, so shadowIntensity is a global scalar here rather than a per
// texel mask. Those belong to the full terrain shader and are separate work. The lighting is a
// two-term ambient plus one directional lobe, which is the shape the recovered constants imply
// but not the exact expression the shipped shader evaluates.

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
    float4   shadowParams;          // x shadowIntensity from AmbianceManager +0xcc
};

Texture2D    baseSampler   : register(t0);
SamplerState baseSamplerState : register(s0);

// The ground normal map. t1 rather than t2 because this shader has no bone buffer.
Texture2D    bumpSampler   : register(t1);
SamplerState bumpSamplerState : register(s1);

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

    // Bump. The ground is a plane so the geometric normal is a constant, which is exactly why
    // the surface reads as flat. Decoding the shipped normal map and rotating it into world
    // space is what gives the slate its relief. The tangent frame is rebuilt from screen space
    // derivatives because the terrain vertices carry no tangent channel.
    {
        float3 nTex = bumpSampler.Sample(bumpSamplerState, input.uv).xyz * 2.0 - 1.0;
        float3 dpdx = ddx(input.worldPos);
        float3 dpdy = ddy(input.worldPos);
        float2 duvdx = ddx(input.uv);
        float2 duvdy = ddy(input.uv);
        float3 tangent = dpdx * duvdy.y - dpdy * duvdx.y;
        float3 bitangent = dpdy * duvdx.x - dpdx * duvdy.x;
        tangent = normalize(tangent);
        bitangent = normalize(bitangent);
        n = normalize(n + (tangent * nTex.x + bitangent * nTex.y) * 1.0);
    }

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
    // shadowIntensity attenuates the direct term, the way a shadow removes direct light and
    // leaves ambient. Recovered from AmbianceManager::GetShadowIntensity 0x180032cc0.
    float shadow = saturate(1.0 - shadowParams.x);
    float3 direct = lightColor.rgb * (lightColor.a * wrapped * shadow);

    float3 colour = albedo.rgb * (ambient + direct);

    // Distance fade toward the far plane, standing in for the shipped fog.
    float dist = length(input.worldPos - cameraOrigin.xyz);
    float fog = saturate((dist - fogParams.x) / max(1e-3, fogParams.y - fogParams.x));
    colour = lerp(colour, groundAmbientColor.rgb * 0.5, fog * fogParams.z);

    return float4(colour, 1.0);
}
