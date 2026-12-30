// Reference model: B = A * 8'hFB (251), full 16-bit unsigned product. Combinational.
module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    assign B = {8'd0, A} * 16'd251;
endmodule
