`default_nettype wire

// Submodule: smaller of two 8-bit unsigned numbers (combinational)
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
    wire [7:0] min_ab, min_abc;
    reg  [7:0] stage1;   // min(a,b,c) sampled at the previous rising edge

    Ref_min2 u_ab  (.data_a(a),      .data_b(b), .data_min(min_ab));
    Ref_min2 u_abc (.data_a(min_ab), .data_b(c), .data_min(min_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage1 <= 8'd0;
            d      <= 8'd0;
        end else begin
            stage1 <= min_abc;
            d      <= stage1;
        end
    end
endmodule
