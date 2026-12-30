// Reference model: minimum of three 8-bit unsigned numbers built from a registered 2-input
// "smaller of two" submodule: two compares in the first stage, one in the second stage.
// d at an edge = min(a,b,c) sampled at the previous edge; async active-low reset clears everything.
module Ref_min2 (
    input            clk,
    input            rst_n,
    input      [7:0] data_a,
    input      [7:0] data_b,
    output reg [7:0] data_c
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) data_c <= 8'd0;
        else        data_c <= (data_a < data_b) ? data_a : data_b;
    end
endmodule

module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output [7:0] d
);
    wire [7:0] min_ab, min_ac;
    Ref_min2 u_ab  (.clk(clk), .rst_n(rst_n), .data_a(a),      .data_b(b),      .data_c(min_ab));
    Ref_min2 u_ac  (.clk(clk), .rst_n(rst_n), .data_a(a),      .data_b(c),      .data_c(min_ac));
    Ref_min2 u_out (.clk(clk), .rst_n(rst_n), .data_a(min_ab), .data_b(min_ac), .data_c(d));
endmodule
