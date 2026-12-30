module Ref_min2 (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [7:0] data_a,
    input  logic [7:0] data_b,
    output logic [7:0] data_out
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_out <= 8'd0;
        end else begin
            data_out <= (data_a < data_b) ? data_a : data_b;
        end
    end
endmodule

module RefModule (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic [7:0] c,
    output logic [7:0] d
);
    logic [7:0] min_ab, min_ac;

    Ref_min2 u_ab (.clk(clk), .rst_n(rst_n), .data_a(a),      .data_b(b),      .data_out(min_ab));
    Ref_min2 u_ac (.clk(clk), .rst_n(rst_n), .data_a(a),      .data_b(c),      .data_out(min_ac));
    Ref_min2 u_d  (.clk(clk), .rst_n(rst_n), .data_a(min_ab), .data_b(min_ac), .data_out(d));
endmodule
