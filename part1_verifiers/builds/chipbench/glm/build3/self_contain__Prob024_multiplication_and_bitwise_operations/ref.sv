module RefModule (
    input wire clk,
    input logic [7:0] A,
    output logic [15:0] B
);
    assign B = (A << 8) - (A << 2) - A;
endmodule

