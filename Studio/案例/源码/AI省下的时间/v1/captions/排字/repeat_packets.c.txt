#include <libavformat/avformat.h>
#include <libavutil/error.h>
#include <stdio.h>
#include <stdlib.h>

static int report_error(int error, const char *message) {
    char buffer[AV_ERROR_MAX_STRING_SIZE];
    av_strerror(error, buffer, sizeof(buffer));
    fprintf(stderr, "%s: %s\n", message, buffer);
    return 1;
}

int main(int argc, char **argv) {
    if (argc != 5) {
        fprintf(stderr, "Usage: %s encoded.mov frame-counts.txt output.mov expected-total\n", argv[0]);
        return 1;
    }
    AVFormatContext *input = NULL;
    AVFormatContext *output = NULL;
    FILE *counts = fopen(argv[2], "r");
    if (!counts) { perror("Opening frame counts"); return 1; }
    int error = avformat_open_input(&input, argv[1], NULL, NULL);
    if (error < 0) return report_error(error, "Opening encoded frames");
    error = avformat_find_stream_info(input, NULL);
    if (error < 0) return report_error(error, "Reading encoded stream");
    int stream_index = av_find_best_stream(input, AVMEDIA_TYPE_VIDEO, -1, -1, NULL, 0);
    if (stream_index < 0) return report_error(stream_index, "Finding encoded video");
    error = avformat_alloc_output_context2(&output, NULL, "mov", argv[3]);
    if (error < 0) return report_error(error, "Creating output");
    AVStream *video = avformat_new_stream(output, NULL);
    if (!video) return report_error(AVERROR(ENOMEM), "Creating output stream");
    error = avcodec_parameters_copy(video->codecpar, input->streams[stream_index]->codecpar);
    if (error < 0) return report_error(error, "Copying codec settings");
    AVRational rate = input->streams[stream_index]->avg_frame_rate;
    if (rate.num <= 0 || rate.den <= 0) {
        return report_error(AVERROR(EINVAL), "Invalid subtitle frame rate");
    }
    AVRational frame_time = av_inv_q(rate);
    video->time_base = frame_time;
    video->avg_frame_rate = av_inv_q(frame_time);
    error = avio_open(&output->pb, argv[3], AVIO_FLAG_WRITE);
    if (error < 0) return report_error(error, "Opening output");
    error = avformat_write_header(output, NULL);
    if (error < 0) return report_error(error, "Writing MOV header");
    AVPacket *source = av_packet_alloc();
    AVPacket *sample = av_packet_alloc();
    if (!source || !sample) return report_error(AVERROR(ENOMEM), "Allocating packets");
    int64_t frame = 0;
    int distinct = 0;
    while ((error = av_read_frame(input, source)) >= 0) {
        if (source->stream_index != stream_index) { av_packet_unref(source); continue; }
        int count;
        if (fscanf(counts, "%d", &count) != 1 || count < 1) {
            fprintf(stderr, "Missing frame count for sample %d\n", distinct);
            return 1;
        }
        for (int i = 0; i < count; ++i) {
            error = av_packet_ref(sample, source);
            if (error < 0) return report_error(error, "Referencing encoded frame");
            sample->stream_index = video->index;
            sample->pts = sample->dts = av_rescale_q(frame, frame_time, video->time_base);
            sample->duration = av_rescale_q(frame + 1, frame_time, video->time_base) - sample->pts;
            sample->pos = -1;
            error = av_interleaved_write_frame(output, sample);
            if (error < 0) return report_error(error, "Writing output frame");
            ++frame;
        }
        ++distinct;
        av_packet_unref(source);
    }
    if (error != AVERROR_EOF) return report_error(error, "Reading encoded frames");
    int remaining;
    if (fscanf(counts, "%d", &remaining) != EOF || frame != atoll(argv[4])) {
        fprintf(stderr, "Frame counts do not match the source timeline\n");
        return 1;
    }
    error = av_write_trailer(output);
    if (error < 0) return report_error(error, "Writing MOV trailer");
    av_packet_free(&source);
    av_packet_free(&sample);
    avformat_close_input(&input);
    avio_closep(&output->pb);
    avformat_free_context(output);
    fclose(counts);
    fprintf(stderr, "Wrote %lld video frames from %d subtitle states\n", (long long)frame, distinct);
    return 0;
}
