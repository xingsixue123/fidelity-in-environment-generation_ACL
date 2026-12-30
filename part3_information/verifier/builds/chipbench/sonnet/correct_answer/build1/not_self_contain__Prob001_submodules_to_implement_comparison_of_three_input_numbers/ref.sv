// Reference model: minimum of three 8-bit unsigned numbers, two-register latency,
// active-low asynchronous reset.
//   edge k   : stage registers <= a,b,c            (inputs sampled)
//   edge k+1 : d <= min(stage registers)           (d shows min of the values sampled at edge k)
// While rst_n is low everything is 0; after release d stays 0 through the first
// rising edge and first shows a minimum after the second rising edge.

module Ref_min2 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] min_out
);
    assign min_out = (data_b < data_a) ? data_b : data_a;
endmodule

module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output reg [7:0] d
);
    reg  [7:0] a_q, b_q, c_q;
    wire [7:0] m_ab, m_abc;

    Ref_min2 u_ab  (.data_a(a_q), .data_b(b_q), .min_out(m_ab));
    Ref_min2 u_abc (.data_a(m_ab), .data_b(c_q), .min_out(m_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_q <= 8'd0;
            b_q <= 8'd0;
            c_q <= 8'd0;
            d   <= 8'd0;
        end else begin
            a_q <= a;
            b_q <= b;
            c_q <= c;
            d   <= m_abc;
        end
    end
endmodule
