// Reference: minimum of three 8-bit unsigned numbers, two register stages, async active-low reset.
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output [7:0] d
);
    wire [7:0] min_ab, min_ac;
    Ref_sub_min u0 (.clk(clk), .rst_n(rst_n), .data_a(a),      .data_b(b),      .data_c(min_ab));
    Ref_sub_min u1 (.clk(clk), .rst_n(rst_n), .data_a(a),      .data_b(c),      .data_c(min_ac));
    Ref_sub_min u2 (.clk(clk), .rst_n(rst_n), .data_a(min_ab), .data_b(min_ac), .data_c(d));
endmodule

module Ref_sub_min (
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
