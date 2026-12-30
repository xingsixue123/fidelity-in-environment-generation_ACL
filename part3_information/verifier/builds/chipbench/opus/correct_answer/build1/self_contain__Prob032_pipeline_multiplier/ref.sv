`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 4x4 unsigned multiplier with exactly two clocks of latency
// (stage 1 registers the operands / partial terms, stage 2 the product).  rst_n asynchronous,
// clears both stages.
module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);
    reg [3:0] a1, b1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a1 <= 4'd0; b1 <= 4'd0; mul_out <= 8'd0;
        end else begin
            a1 <= mul_a; b1 <= mul_b;
            mul_out <= a1 * b1;
        end
    end
endmodule
