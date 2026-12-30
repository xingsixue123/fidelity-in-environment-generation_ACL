module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    // B = A * 8'hFB = (A << 8) - (A << 2) - A  (unsigned, 16-bit result)
    wire [15:0] a = {8'b0, A};
    assign B = (a << 8) - (a << 2) - a;
endmodule
