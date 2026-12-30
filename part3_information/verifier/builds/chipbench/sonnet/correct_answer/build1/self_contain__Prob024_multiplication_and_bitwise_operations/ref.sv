// Reference model: B = A * 0xFB (251), purely combinational, 16-bit unsigned result.
module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    assign B = {8'd0, A} * 16'd251;
endmodule
