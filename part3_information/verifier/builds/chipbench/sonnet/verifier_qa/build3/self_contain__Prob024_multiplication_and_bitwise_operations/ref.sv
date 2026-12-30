module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    // B = A * 0xFB (251), 16-bit result (max 255*251 = 64005 fits in 16 bits)
    assign B = {8'b0, A} * 16'd251;
endmodule
