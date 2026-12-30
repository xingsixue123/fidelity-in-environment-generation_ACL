module RefModule (
    input  wire [7:0]  A,
    output wire [15:0] B
);
    // B = A * 0xFB, full 16-bit unsigned product
    assign B = {8'd0, A} * 16'h00FB;
endmodule
