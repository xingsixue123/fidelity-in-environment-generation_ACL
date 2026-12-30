// Reference model: B = A * 8'hFB (251), 16-bit result (max 255*251 = 64005 fits in 16 bits).
module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    assign B = {8'b0, A} * 16'd251;
endmodule
