module RefModule(
    input [3:0] A_in, B_in,
    input C_1,
    output [3:0] S,
    output CO
);
    wire [4:0] total;
    assign total = {1'b0,A_in} + {1'b0,B_in} + C_1;
    assign S = total[3:0];
    assign CO = total[4];
endmodule
