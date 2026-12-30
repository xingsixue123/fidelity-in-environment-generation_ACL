module RefModule (
    input  wire [7:0]  A,
    output wire [15:0] B
);
    // B = A * 8'hFB = A * 251, exact 16-bit result (max 255*251 = 64005 < 65536, no truncation)
    assign B = {8'b0, A} * 16'd251;
endmodule
