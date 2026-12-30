module Ref_cmp2 (
    input            clk,
    input            rst_n,
    input      [7:0] data_a,
    input      [7:0] data_b,
    output reg [7:0] data_min
);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_min <= 8'd0;
        end else begin
            data_min <= (data_a < data_b) ? data_a : data_b;
        end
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

    wire [7:0] min_ab;
    wire [7:0] min_ac;

    Ref_cmp2 u_cmp_ab (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_a   (a),
        .data_b   (b),
        .data_min (min_ab)
    );

    Ref_cmp2 u_cmp_ac (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_a   (a),
        .data_b   (c),
        .data_min (min_ac)
    );

    Ref_cmp2 u_cmp_final (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_a   (min_ab),
        .data_b   (min_ac),
        .data_min (d)
    );

endmodule
