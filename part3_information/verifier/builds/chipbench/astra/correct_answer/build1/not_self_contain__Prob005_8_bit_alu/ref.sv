// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input [7:0] in_A,
    input [7:0] in_B,
    input [1:0] in_operation,
    output reg [7:0] out_c
);
always @* case(in_operation) 0:out_c=in_A&in_B;1:out_c=in_A|in_B;
 2:out_c=in_A+in_B;3:out_c=in_A+(~in_B);endcase
endmodule
