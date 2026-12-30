// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire [7:0] in_A,
    input wire [7:0] in_B,
    input wire [1:0] in_operation,
    output logic [7:0] out_c);
assign out_c = in_operation==0 ? in_A & in_B : in_operation==1 ? in_A | in_B : in_operation==2 ? in_A + in_B : in_A + (~in_B);
endmodule
