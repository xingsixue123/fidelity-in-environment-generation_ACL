module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    // B = A * 8'hFB (251)
    assign B = {8'b0, A} * 16'd251;
endmodule
