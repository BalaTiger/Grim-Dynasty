// Character shader with GPU skinning.
//
// The skinning maths is the same composition the verified CPU path performs, just moved
// onto the GPU: each vertex takes up to four influences, and its position and normal are
// transformed by the weighted sum of the skin matrices. A skin matrix is animatedWorld
// times inverse(bindWorld), computed in Python and uploaded per frame, so the shader does
// the blend and nothing else.
//
// The blend indices in the vertex buffer are already remapped onto slot numbers 0..55 by
// the exporter, because the mesh stores raw indices in the 0..26 range that refer to a
// separate bone table. Doing the remap at export means the shader can index the array
// directly with no indirection.
//
// Vertex layout is 48 bytes, a reinterleaved subset of the shipped 76 byte vertex: the
// tangent and binormal at +52 and +64 are present in the file but not used here, because
// this pass has no normal mapping yet. That is a stated omission, not an oversight.

cbuffer CharacterConstants : register(b0)
{
    float4x4 worldViewProjection;
    float4x4 normalMatrix;
    // World space offset applied before projection.
    //
    // The offset used to be folded in as an extra matrix multiplied on the left of the
    // world-view-projection. That is ambiguous here: HLSL stores matrices column major by
    // default, so a matrix built row major in C and multiplied on the left does not compose
    // in the order the C code assumes, and the translation ends up applied in the wrong
    // space. Adding the offset as a plain vector before the projection has no such
    // ambiguity.
    float4   anchorDelta;
    float4   cameraOrigin;
    float4   lightPosition;
    float4   lightColor;
    float4   groundAmbientColor;
    float4   skyAmbientColor;
    float4   diffuseColor;
    float4   fogParams;
    float4   shadowParams;   // x = shadowIntensity, AmbianceManager::GetShadowIntensity 0x180032cc0
};

Texture2D    baseSampler : register(t0);
SamplerState baseSamplerState : register(s0);

// RECOVERED: the shipped character material has a normal map, and hero02_nml came out of the
// same archive as the diffuse. The mesh carries no tangent channel, so the tangent frame is
// rebuilt from screen space derivatives. That part is a standard technique rather than
// something recovered from the original, whose vertex format does carry tangents.
Texture2D    bumpSampler : register(t2);
SamplerState bumpSamplerState : register(s2);

// 56 bone matrices. A constant buffer element is capped at 64 KB per buffer, but putting
// 56 matrices in a cbuffer wastes space per draw and complicates changing clips, so they
// arrive as a structured buffer indexed by blend index.
StructuredBuffer<float4x4> bones : register(t1);

struct VSIn
{
    float3 position    : POSITION;
    float3 normal      : NORMAL;
    float2 uv          : TEXCOORD0;
    uint4  blendIndex  : BLENDINDICES;
    float4 blendWeight : BLENDWEIGHT;
};

struct VSOut
{
    float4 position : SV_POSITION;
    float3 worldPos : TEXCOORD0;
    float3 normal   : TEXCOORD1;
    float2 uv       : TEXCOORD2;
};

static const float4x4 identityMatrix = {
    1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1
};

VSOut VSMain(VSIn input)
{
    VSOut o;

    // Sum the weighted skin matrices. Weights are normalised on the export side, but the
    // total is guarded anyway so a vertex with no influences falls back to identity
    // instead of collapsing to the origin.
    float4x4 skin = (float4x4)0;
    float wsum = 0.0;
    [unroll]
    for (int i = 0; i < 4; ++i) {
        const float w = input.blendWeight[i];
        if (w <= 0.0) continue;
        skin += w * bones[input.blendIndex[i]];
        wsum += w;
    }
    if (wsum <= 0.0) skin = identityMatrix;

    const float4 skinnedPos = mul(float4(input.position, 1.0), skin);
    const float3 skinnedNrm = mul(float4(input.normal, 0.0), skin).xyz;

    const float3 placedPos = skinnedPos.xyz + anchorDelta.xyz;
    o.position = mul(float4(placedPos, 1.0), worldViewProjection);
    o.worldPos = placedPos;
    o.normal = normalize(mul(float4(skinnedNrm, 0.0), normalMatrix).xyz);
    o.uv = input.uv;
    return o;
}

float4 PSMain(VSOut input) : SV_TARGET
{
    float4 albedo = baseSampler.Sample(baseSamplerState, input.uv);
    albedo.rgb *= diffuseColor.rgb;

    // The shipped character texture carries its shading in the alpha channel for some
    // parts, so a fully transparent texel is dropped rather than drawn black.
    clip(albedo.a - 0.04);

    float3 n = normalize(input.normal);

    // Bump. Note the figure occupies too little of the frame for this to be easy to see; the
    // ground is where the effect is visible, and it uses the same technique.
    {
        float3 nTex = bumpSampler.Sample(bumpSamplerState, input.uv).xyz * 2.0 - 1.0;
        float3 dpdx = ddx(input.worldPos);
        float3 dpdy = ddy(input.worldPos);
        float2 duvdx = ddx(input.uv);
        float2 duvdy = ddy(input.uv);
        float3 tangent = normalize(dpdx * duvdy.y - dpdy * duvdx.y);
        float3 bitangent = normalize(dpdy * duvdx.x - dpdx * duvdy.x);
        n = normalize(n + (tangent * nTex.x + bitangent * nTex.y) * 0.6);
    }

    const float3 l = normalize(lightPosition.xyz);

    // Same two term lighting as the terrain: hemispheric ambient plus one directional
    // lobe. Keeping it identical means the figure sits in the same light as the floor.
    const float up = saturate(n.y * 0.5 + 0.5);
    const float3 ambient = lerp(groundAmbientColor.rgb, skyAmbientColor.rgb, up);
    const float ndl = dot(n, l);
    const float wrapped = saturate((ndl + 0.35) / 1.35);
    // shadowIntensity attenuates the direct term, the way a shadow removes direct light and
    // leaves ambient behind. Recovered from AmbianceManager::GetShadowIntensity 0x180032cc0.
    const float shadow = saturate(1.0 - shadowParams.x);
    const float3 direct = lightColor.rgb * (lightColor.a * wrapped * shadow);

    float3 colour = albedo.rgb * (ambient + direct);

    const float dist = length(input.worldPos - cameraOrigin.xyz);
    const float fog = saturate((dist - fogParams.x) / max(1e-3, fogParams.y - fogParams.x));
    colour = lerp(colour, groundAmbientColor.rgb * 0.5, fog * fogParams.z);

    return float4(colour, 1.0);
}
