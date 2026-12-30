module RefModule(
    input [7:0] A,
    output [15:0] B
);
    assign B = {8'b0, A} * 16'h00FB;
endmodule
