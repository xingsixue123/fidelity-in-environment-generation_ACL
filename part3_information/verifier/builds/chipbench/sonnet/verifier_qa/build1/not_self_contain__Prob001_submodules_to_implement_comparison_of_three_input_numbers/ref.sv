// helper: minimum of two 8-bit unsigned numbers
module Ref_min2 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] data_min
);
    assign data_min = (data_a < data_b) ? data_a : data_b;
endmodule

// Minimum of three 8-bit unsigned inputs with two cycles of latency.
// Stage 1 registers min(a,b) and c; stage 2 registers min(stage-1 values) into d.
// Active-low asynchronous reset clears every register (including the stage-1 registers).
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output reg [7:0] d
);
    wire [7:0] min_ab;
    wire [7:0] min_abc;
    reg  [7:0] min_ab_q;
    reg  [7:0] c_q;

    Ref_min2 u_ab  (.data_a(a),        .data_b(b),   .data_min(min_ab));
    Ref_min2 u_abc (.data_a(min_ab_q), .data_b(c_q), .data_min(min_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            min_ab_q <= 8'd0;
            c_q      <= 8'd0;
            d        <= 8'd0;
        end else begin
            min_ab_q <= min_ab;
            c_q      <= c;
            d        <= min_abc;
        end
    end
endmodule
