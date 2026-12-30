module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    // B = A * 8'hFB (251), purely combinational
    assign B = A * 16'd251;
endmodule
