// Reference: B = A * 8'hFB (251), 16-bit result.
module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    assign B = A * 16'd251;
endmodule
