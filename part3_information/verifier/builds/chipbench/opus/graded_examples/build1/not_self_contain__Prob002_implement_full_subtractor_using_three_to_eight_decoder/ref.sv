module RefModule (
    input  wire A,
    input  wire B,
    input  wire Ci,
    output wire D,
    output wire Co
);
    // full subtractor A - B - Ci: D = difference, Co = borrow out
    // minterms over {A,B,Ci}: D = m1|m2|m4|m7, Co = m1|m2|m3|m7
    wire [7:0] m = 8'b1 << {A, B, Ci};
    assign D  = m[1] | m[2] | m[4] | m[7];
    assign Co = m[1] | m[2] | m[3] | m[7];
endmodule
