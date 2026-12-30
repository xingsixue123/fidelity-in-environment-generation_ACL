module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a,
    input  wire [7:0] b,
    input  wire [7:0] c,
    output reg  [7:0] d
);
    wire [7:0] min_ab, min_abc;
    reg  [7:0] stage1;

    Ref_min2 u_ab  (.data_a(a),      .data_b(b), .data_min(min_ab));
    Ref_min2 u_abc (.data_a(min_ab), .data_b(c), .data_min(min_abc));

    // two cycles of latency, asynchronous active-low reset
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

module Ref_min2 (
    input  wire [7:0] data_a,
    input  wire [7:0] data_b,
    output wire [7:0] data_min
);
    assign data_min = (data_a < data_b) ? data_a : data_b;
endmodule
