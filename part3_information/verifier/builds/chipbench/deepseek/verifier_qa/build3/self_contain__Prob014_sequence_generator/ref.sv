`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    output reg data
);
    reg [5:0] sr;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr <= 6'b001011;
            data <= 1'b0;
        end else begin
            data <= sr[5];
            sr <= {sr[4:0], sr[5]};
        end
    end
endmodule
