module TopModule (
    input  wire [7:0]  A,
    output wire [15:0] B
);
    // A * 0xFB = A * (256 - 4 - 1) = (A << 8) - (A << 2) - A
    // Two subtractors and no multiplier.
    assign B = ({A, 8'b0}) - ({6'b0, A, 2'b0}) - {8'b0, A};
endmodule
