module Ref_min2 (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_a,
    input  wire [7:0] data_b,
    output reg  [7:0] data_min
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            data_min <= 8'd0;
        else
            data_min <= (data_a < data_b) ? data_a : data_b;
    end
endmodule

module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a,
    input  wire [7:0] b,
    input  wire [7:0] c,
    output wire [7:0] d
);
    wire [7:0] min_ab;
    wire [7:0] min_ac;

    Ref_min2 u_min_ab (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_a   (a),
        .data_b   (b),
        .data_min (min_ab)
    );

    Ref_min2 u_min_ac (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_a   (a),
        .data_b   (c),
        .data_min (min_ac)
    );

    Ref_min2 u_min_all (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_a   (min_ab),
        .data_b   (min_ac),
        .data_min (d)
    );
endmodule
