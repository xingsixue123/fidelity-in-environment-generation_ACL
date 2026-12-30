// Submodule: outputs the smaller of two 8-bit unsigned numbers
module Ref_compare_min_8 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] min_out
);
    assign min_out = (data_a < data_b) ? data_a : data_b;
endmodule

module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output reg [7:0] d
);
    reg  [7:0] a_r, b_r, c_r;   // inputs sampled at the previous rising edge
    wire [7:0] min_ab, min_abc;

    Ref_compare_min_8 u_cmp0 (.data_a(a_r),     .data_b(b_r), .min_out(min_ab));
    Ref_compare_min_8 u_cmp1 (.data_a(min_ab),  .data_b(c_r), .min_out(min_abc));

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
            d   <= min_abc;
        end
    end
endmodule
