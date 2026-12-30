module RefModule(
    input  logic [7:0] A,
    output logic [15:0] B
);
    wire [15:0] neg2 = {A, 6'b0};
    wire [15:0] sub4 = {A, 2'b00};
    assign B = neg2 - sub4 + A;
endmodule
