// Reference model: minimum of three 8-bit unsigned numbers, two register stages.
// Stage 1 (edge k):   m1 <= min(a,b), c1 <= c
// Stage 2 (edge k+1): d  <= min(m1,c1)
// => d after edge k+1 equals min(a,b,c) sampled at edge k; d is 0 in reset and after the first
//    edge following reset release. rst_n is an active-low ASYNCHRONOUS reset (clears everything).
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
    reg  [7:0] m1, c1;
    wire [7:0] min_ab, min_all;

    Ref_min2 u_ab  (.data_a(a),  .data_b(b),  .data_min(min_ab));
    Ref_min2 u_abc (.data_a(m1), .data_b(c1), .data_min(min_all));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            m1 <= 8'd0;
            c1 <= 8'd0;
            d  <= 8'd0;
        end else begin
            m1 <= min_ab;
            c1 <= c;
            d  <= min_all;
        end
    end
endmodule
