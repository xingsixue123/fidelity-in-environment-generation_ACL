// Reference model: 4-bit adder with carry-in; {CO,S} = A_in + B_in + C_1 (purely combinational).
// (The carry look-ahead equations G_i=A_i&B_i, P_i=A_i^B_i, S_i=P_i^C_(i-1), C_i=G_i|(P_i&C_(i-1))
//  with C_(-1)=C_1 and CO=C_3 are exactly a binary addition.)
module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    wire [4:0] total = {1'b0, A_in} + {1'b0, B_in} + {4'b0000, C_1};
    assign S  = total[3:0];
    assign CO = total[4];
endmodule
