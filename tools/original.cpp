// Plays a song of the demo with st3play, the replayer of Scream Tracker 3 in the C++ port, one channel at a time,
// for tools/ear.py: it does not depend on tools/music.py, so it can find its errors too.
// Usage: original MUSIC0.S3M first_order seconds output [rate]
// output.pcm: 22100 Hz, or 44200 (a whole number of samples for each tick at 125 and at 130), for each sample 8 channels of 16 bits (left and right together). output.ticks: for each tick 2 + 8 * 4
// numbers of 32 bits: its first sample, order << 8 | row, then for each channel instrument, notes started, Hz of its sample, volume (0-63).
// Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
#include "Music/st3play.cpp"
#include <cstdio>
#include <vector>

namespace AudioPlayer
{
    uint32_t getSamplePosition() { return 0; }
    bool openMixer(uint32_t audioFreq, int32_t & left, uint32_t & total) { left = 0; total = 0; samplesPerTick = 0; return true; }
    void closeMixer() {}
}

int main(int argc, char ** argv)
{
    if (argc < 5) return fprintf(stderr, "usage: original song.s3m first_order seconds output [rate]\n"), 2;
    const uint32_t CH = 8, RATE = argc > 5 ? (uint32_t)atoi(argv[5]) : 22100;
    std::vector<uint8_t> song;
    FILE * f = fopen(argv[1], "rb");
    if (!f) return perror(argv[1]), 1;
    for (int c; (c = fgetc(f)) != EOF;) song.push_back((uint8_t)c);
    fclose(f);
    if (!st3play::PlaySong(song.data(), (uint32_t)song.size(), true, RATE, (uint32_t)strtol(argv[2], nullptr, 16))) return fprintf(stderr, "not a song\n"), 1;
    FILE * pcm = fopen((std::string(argv[4]) + ".pcm").c_str(), "wb"), * ticks = fopen((std::string(argv[4]) + ".ticks").c_str(), "wb");
    if (!pcm || !ticks) return perror(argv[4]), 1;
    uint32_t end = (uint32_t)(atof(argv[3]) * RATE), started[CH] = {};
    for (uint32_t now = 0; now < end; now += samplesPerTick)
    {
        uint32_t pos[CH]; void * before[CH];
        for (uint32_t c = 0; c < CH; c++) pos[c] = voice[c].m_pos, before[c] = (void *)voice[c].m_mixfunc;
        dorow();
        std::vector<int16_t> out(samplesPerTick * CH);
        int32_t log[2 + CH * 4] = { (int32_t)now, (np_ord - 1) << 8 | np_row };
        voice_t all[32];
        memcpy(all, voice, sizeof all);
        for (uint32_t c = 0; c < CH; c++)
        {
            for (uint32_t k = 0; k < 32; k++) if (k != c) voice[k].m_mixfunc = nullptr;
            if (voice[c].m_mixfunc && (voice[c].m_pos < pos[c] && !(voice[c].m_loopflag && voice[c].m_pos >= voice[c].m_loopbeg && voice[c].m_loopbeg) || !before[c])) started[c]++;
            log[2 + c * 4] = voice[c].m_mixfunc ? chn[c].lastins : 0; log[3 + c * 4] = started[c];
            log[4 + c * 4] = (int32_t)((double)voice[c].m_speed / 65536 * RATE); log[5 + c * 4] = chn[c].avol;
            for (uint32_t at = 0; at < samplesPerTick;)
            {
                int32_t n = samplesPerTick - at < MIX_BUF_SAMPLES ? samplesPerTick - at : MIX_BUF_SAMPLES;
                std::vector<int16_t> stereo(n * 2);
                mixAudio(stereo.data(), n);
                for (int32_t i = 0; i < n; i++) out[(at + i) * CH + c] = (int16_t)((stereo[i * 2] + stereo[i * 2 + 1]) / 2);
                at += n;
            }
            all[c] = voice[c];
            memcpy(voice, all, sizeof all);
        }
        fwrite(out.data(), 2, out.size(), pcm); fwrite(log, 4, 2 + CH * 4, ticks);
    }
    fclose(pcm); fclose(ticks);
}
