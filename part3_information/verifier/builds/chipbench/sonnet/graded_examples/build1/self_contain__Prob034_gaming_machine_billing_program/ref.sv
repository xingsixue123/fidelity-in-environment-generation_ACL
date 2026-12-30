`timescale 1ns/1ps
`default_nettype wire
// Gaming machine billing, active-low ASYNCHRONOUS reset (remain=0, yellow=0, red=0).
//   set=1 : remain += money, NO deduction in that cycle (charging has priority)
//   set=0 : remain -= 1 (normal) or 2 (boost); if remain is smaller than that amount it holds
//   yellow/red are registered flags computed from the present (pre-edge) remain and boost:
//     yellow <= 0 < remain < 10 ;  red <= boost ? remain < 2 : remain < 1
// remain is a 10-bit register (the testbench never lets remain+money exceed 1023, overflow is not specified).
module RefModule (
    input  wire         clk,
    input  wire         rst_n,
    input  wire [9:0]   money,
    input  wire         set,
    input  wire         boost,
    output reg  [9:0]   remain,
    output reg          yellow,
    output reg          red
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
            if (set)
                remain <= remain + money;
            else if (boost) begin
                if (remain >= 10'd2) remain <= remain - 10'd2;
            end else begin
                if (remain >= 10'd1) remain <= remain - 10'd1;
            end
        end
    end
endmodule
