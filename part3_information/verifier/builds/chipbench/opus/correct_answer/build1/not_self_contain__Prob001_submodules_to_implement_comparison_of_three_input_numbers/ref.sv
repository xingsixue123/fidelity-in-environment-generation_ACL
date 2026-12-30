`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: minimum of three unsigned 8-bit inputs, two cycles of latency.
// Inputs are registered at one rising edge, the registered minimum appears at the next one.
// rst_n: asynchronous, active low; all registers (including the input stage) are cleared,
// so d stays 0 until the second rising edge after release.
module Ref_min2 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] data_min
);
    assign data_min = (data_a < data_b) ? data_a : data_b;
endmodule

module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    input      [7:0] c,
    output reg [7:0] d
);
    reg  [7:0] ra, rb, rc;
    wire [7:0] m_ab, m_abc;

    Ref_min2 u0 (.data_a(ra),   .data_b(rb), .data_min(m_ab));
    Ref_min2 u1 (.data_a(m_ab), .data_b(rc), .data_min(m_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ra <= 8'd0; rb <= 8'd0; rc <= 8'd0; d <= 8'd0;
        end else begin
            ra <= a; rb <= b; rc <= c;
            d  <= m_abc;
        end
    end
endmodule
