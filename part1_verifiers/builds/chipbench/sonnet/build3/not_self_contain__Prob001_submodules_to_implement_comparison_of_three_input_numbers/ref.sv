// Reference: minimum of three 8-bit unsigned values, two cycles of latency, async active-low reset.
module Ref_min2 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] data_min
);
    assign data_min = (data_a < data_b) ? data_a : data_b;
endmodule

module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output reg [7:0] d
);
    reg  [7:0] a_r, b_r, c_r;     // stage 1: inputs sampled at the previous edge
    wire [7:0] m_ab, m_abc;

    Ref_min2 u_ab  (.data_a(a_r), .data_b(b_r), .data_min(m_ab));
    Ref_min2 u_abc (.data_a(m_ab), .data_b(c_r), .data_min(m_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_r <= 8'd0;
            b_r <= 8'd0;
            c_r <= 8'd0;
            d   <= 8'd0;
        end else begin
            a_r <= a;
            b_r <= b;
            c_r <= c;
            d   <= m_abc;
        end
    end
endmodule
