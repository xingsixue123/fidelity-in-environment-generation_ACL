`timescale 1ns/1ps
`default_nettype wire
// 4-bit Gray code counter that advances once every two clock cycles.
// After reset (async, active low) gray_out = 0000; the first 0001 appears at the 2nd rising edge with rst_n high.
// Each advance: gray -> binary -> +1 -> gray.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    output reg  [3:0] gray_out
);
    reg phase;                       // 0: first cycle of a pair, 1: second cycle (advance on this edge)

    // Gray-code value that the counter would hold after one more increment
    wire [3:0] bin_cur  = {gray_out[3],
                           gray_out[3] ^ gray_out[2],
                           gray_out[3] ^ gray_out[2] ^ gray_out[1],
                           gray_out[3] ^ gray_out[2] ^ gray_out[1] ^ gray_out[0]};
    wire [3:0] bin_next = bin_cur + 4'd1;
    wire [3:0] gray_nxt = bin_next ^ (bin_next >> 1);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase    <= 1'b0;
            gray_out <= 4'b0000;
        end else begin
            phase <= ~phase;
            if (phase) gray_out <= gray_nxt;
        end
    end
endmodule
