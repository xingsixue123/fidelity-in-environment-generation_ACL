`timescale 1ns/1ps
`default_nettype wire
// 4x4 unsigned pipelined multiplier, 2-cycle latency, active-low ASYNCHRONOUS reset (clears every pipeline register).
//   stage 1: registers the partial-sum terms of the current inputs
//   stage 2: registers their final sum into mul_out
// Inputs applied before edge k appear on mul_out right after edge k+1.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [3:0] mul_a,
    input  wire [3:0] mul_b,
    output reg  [7:0] mul_out
);
    wire [7:0] pp0 = mul_b[0] ? {4'b0000, mul_a}        : 8'd0;
    wire [7:0] pp1 = mul_b[1] ? {3'b000,  mul_a, 1'b0}  : 8'd0;
    wire [7:0] pp2 = mul_b[2] ? {2'b00,   mul_a, 2'b00} : 8'd0;
    wire [7:0] pp3 = mul_b[3] ? {1'b0,    mul_a, 3'b000}: 8'd0;

    reg [7:0] sum01, sum23;                      // stage 1

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum01   <= 8'd0;
            sum23   <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            sum01   <= pp0 + pp1;
            sum23   <= pp2 + pp3;
            mul_out <= sum01 + sum23;            // stage 2
        end
    end
endmodule
