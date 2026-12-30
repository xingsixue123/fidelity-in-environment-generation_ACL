`timescale 1ns/1ps
`default_nettype wire
// Toggle-flag pulse synchroniser.
//  clk_fast domain : q_fast toggles at every rising clk_fast edge where data_in == 1 (level sampled).
//  clk_slow domain : 2-flop synchroniser (s0, s1) + 1 delay flop (s2); data_out = s1 ^ s2.
//  => after the clk_fast edge E that samples data_in=1, data_out is 1 from the 2nd rising clk_slow edge after E
//     until the 3rd rising clk_slow edge after E (one clk_slow period wide).
//  rst_n: asynchronous, active low; clears every flop, so data_out = 0 while rst_n is low.
module RefModule (
    input  wire clk_fast,
    input  wire clk_slow,
    input  wire rst_n,
    input  wire data_in,
    output wire data_out
);
    reg q_fast;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       q_fast <= 1'b0;
        else if (data_in) q_fast <= ~q_fast;
    end

    reg s0, s1, s2;
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s0 <= 1'b0; s1 <= 1'b0; s2 <= 1'b0;
        end else begin
            s0 <= q_fast;
            s1 <= s0;
            s2 <= s1;
        end
    end

    assign data_out = s1 ^ s2;
endmodule
