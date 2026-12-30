module RefModule(input logic [7:0] A, output logic [15:0] B);
    assign B = A * 8'hFB;
endmodule
