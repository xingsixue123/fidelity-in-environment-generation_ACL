`timescale 1ns/1ps
`default_nettype wire
// combinational "smaller of two" submodule (private name, never clashes with the candidate's own submodule)
module Ref_min2 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] data_min
);
    assign data_min = (data_a < data_b) ? data_a : data_b;
endmodule

// d = min(a,b,c) with two cycles of latency: the inputs sampled at a rising edge appear on d after the NEXT rising edge.
// rst_n: active-low ASYNCHRONOUS reset; d = 0 while rst_n is low and through the first rising edge after release.
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output reg [7:0] d
);
    wire [7:0] m_ab, m_abc;
    reg  [7:0] m_q;                 // stage 1: min of the inputs sampled at the previous edge
    Ref_min2 u_ab  (.data_a(a),    .data_b(b), .data_min(m_ab));
    Ref_min2 u_abc (.data_a(m_ab), .data_b(c), .data_min(m_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            m_q <= 8'd0;
            d   <= 8'd0;
        end else begin
            m_q <= m_abc;
            d   <= m_q;
        end
    end
endmodule
