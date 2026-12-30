`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output reg match
);
    // 8-bit shift register of the most recent inputs (a_tem[0] = newest bit)
    reg [7:0] a_tem;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'b0;
            match <= 1'b0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            // registered compare of the value a_tem held BEFORE this edge -> match lags a_tem by one cycle
            match <= (a_tem == 8'b0111_0001);
        end
    end
endmodule
