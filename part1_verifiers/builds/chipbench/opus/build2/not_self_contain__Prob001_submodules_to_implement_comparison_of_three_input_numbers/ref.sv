`timescale 1 ps/1 ps
// Reference: minimum of three unsigned 8-bit numbers, two pipeline stages.
//   edge k  : stage register <= min(a,b,c)   (async reset to 0)
//   edge k+1: d <= stage register            (async reset to 0)
module Ref_min2 (
    input  wire [7:0] data_a,
    input  wire [7:0] data_b,
    output wire [7:0] data_c
);
    assign data_c = (data_a < data_b) ? data_a : data_b;
endmodule

module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a,
    input  wire [7:0] b,
    input  wire [7:0] c,
    output reg  [7:0] d
);
    wire [7:0] min_ab, min_abc;
    reg  [7:0] stage;
    Ref_min2 u0 (.data_a(a),      .data_b(b), .data_c(min_ab));
    Ref_min2 u1 (.data_a(min_ab), .data_b(c), .data_c(min_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage <= 8'd0;
            d     <= 8'd0;
        end else begin
            stage <= min_abc;
            d     <= stage;
        end
    end
endmodule
