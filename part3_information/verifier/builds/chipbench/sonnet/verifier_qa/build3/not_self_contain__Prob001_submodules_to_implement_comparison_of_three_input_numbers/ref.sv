// two-input unsigned minimum (helper, name cannot clash with a designer's)
module Ref_min2 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] data_o
);
    assign data_o = (data_a < data_b) ? data_a : data_b;
endmodule

module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output reg [7:0] d
);
    // stage 1: inputs sampled; stage 2: d takes the minimum of the sampled inputs
    reg  [7:0] ra, rb, rc;
    wire [7:0] m_ab, m_abc;

    Ref_min2 u_ab  (.data_a(ra),   .data_b(rb), .data_o(m_ab));
    Ref_min2 u_abc (.data_a(m_ab), .data_b(rc), .data_o(m_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ra <= 8'd0; rb <= 8'd0; rc <= 8'd0;
            d  <= 8'd0;
        end else begin
            ra <= a; rb <= b; rc <= c;
            d  <= m_abc;
        end
    end
endmodule
