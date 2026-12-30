module RefModule(
    input [7:0] A, output logic [15:0] B
);
    wire [15:0] a = A;
    assign B = (a << 8) - (a << 2) - a;
endmodule
