`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input [3:0] mul_a,
    input [3:0] mul_b,
    output reg [7:0] mul_out
);
    reg [7:0] stage1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage1 <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            stage1 <= mul_a * mul_b;
            mul_out <= stage1;
        end
    end
endmodule
