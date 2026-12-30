// Reference model: B = A * 8'hFB (unsigned, 16 bits).
module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    assign B = A * 16'd251;
endmodule
