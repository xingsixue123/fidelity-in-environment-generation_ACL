`timescale 1 ps/1 ps
// Reference: 4x4 unsigned pipelined multiplier, latency 2: stage 1 registers the four shifted
// partial products of the inputs, stage 2 registers their sum into mul_out.
// Asynchronous active-low reset clears both stages.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [3:0] mul_a,
    input  wire [3:0] mul_b,
    output reg  [7:0] mul_out
);
    reg [7:0] pp0, pp1, pp2, pp3;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pp0 <= 8'd0; pp1 <= 8'd0; pp2 <= 8'd0; pp3 <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            pp0 <= mul_b[0] ? {4'd0, mul_a}       : 8'd0;
            pp1 <= mul_b[1] ? {3'd0, mul_a, 1'b0} : 8'd0;
            pp2 <= mul_b[2] ? {2'd0, mul_a, 2'b0} : 8'd0;
            pp3 <= mul_b[3] ? {1'd0, mul_a, 3'b0} : 8'd0;
            mul_out <= pp0 + pp1 + pp2 + pp3;
        end
    end
endmodule
