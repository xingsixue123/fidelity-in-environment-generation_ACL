module RefModule (
    input  wire [7:0]  A,
    output wire [15:0] B
);
    assign B = {8'b0, A} * 16'd251;   // A * 0xFB, unsigned
endmodule
