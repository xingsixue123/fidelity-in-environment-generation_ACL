`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input a,
    output reg match
);
    localparam [7:0] PATTERN = 8'b0111_0001;
    reg [7:0] a_tem;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'd0;
            match <= 1'b0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            match <= (a_tem == PATTERN);
        end
    end
endmodule
